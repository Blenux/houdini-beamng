"""Headless in-game verification for exported jbeam vehicles.

Launches BeamNG.drive headless, spawns a vehicle, lets the physics run,
and reports whether the skeleton holds together: positions stay finite
and the vehicle settles instead of exploding. Works by injecting a small
Lua extension into the userpath and reading back a JSON verdict.

Usage:
    python tools/ingame_test.py --model covet            # stock sanity test
    python tools/ingame_test.py --model testpart \
        --vehicle-dir /path/to/vehicle/files           # custom content
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time

GAME = "/home/juso3d/.local/share/Steam/steamapps/common/BeamNG.drive"
BINARY = os.path.join(GAME, "BinLinux/BeamNG.drive.x64")
USERPATH = "/home/juso3d/.local/share/BeamNG/BeamNG.drive/current"

HARNESS_LUA_TEMPLATE = r"""
-- the modmanager scan only runs when the UI reports ready, which never
-- happens in a headless direct-level launch - mount the test zip
-- straight into the VFS instead, no mod-activation state involved
if FS:fileExists('/mods/bngtest.zip') then
  print('HARNESS mounting test zip: ' .. tostring(FS:mount('/mods/bngtest.zip')))
end
core_jobsystem.create(function(job)
  local function emit(tbl)
    print('HARNESS_RESULT ' .. jsonEncode(tbl))
  end
  job.sleep(5.0)
  local veh = nil
  for i = 1, 30 do
    veh = core_vehicles.spawnNewVehicle('__MODEL__', {})
    if veh then break end
    job.sleep(1.0)
  end
  if not veh then
    emit({ok = false, error = 'spawn failed after 30 retries', model = '__MODEL__'})
    return
  end
  print('HARNESS spawned vehicle id=' .. tostring(veh:getId()))
  job.sleep(__SETTLE__)
  local samples = {}
  local steps = math.floor(__DURATION__)
  for i = 1, steps do
    local pos = veh:getPosition()
    samples[#samples + 1] = {i, pos.x, pos.y, pos.z}
    job.sleep(1.0)
  end
  local ok = true
  local problems = {}
  local maxdrift = 0
  local first = samples[1]
  for _, sm in ipairs(samples) do
    for c = 2, 4 do
      local v = sm[c]
      if v ~= v or math.abs(v) > 1e6 then
        ok = false
        problems[#problems + 1] = 'non-finite or huge position'
        break
      end
    end
    local d = math.sqrt((sm[2]-first[2])^2 + (sm[3]-first[3])^2 +
                        (sm[4]-first[4])^2)
    if d > maxdrift then maxdrift = d end
  end
  -- a settled healthy vehicle barely moves; an exploding or
  -- falling-through one covers distance fast
  if maxdrift > __MAXDISP__ then
    ok = false
    problems[#problems + 1] = string.format(
      'drifted %.1fm after settling - exploded or fell through', maxdrift)
  end
  emit({ok = ok, problems = problems, model = '__MODEL__',
        samples = #samples, max_drift = maxdrift,
        final_pos = samples[#samples]})
end, 0.5)
"""


MOD_ZIP = os.path.join(USERPATH, "mods", "bngtest.zip")


def install_mod(vehicle_dir: str | None, model: str) -> None:
    """Pack the test vehicle as a zip mod - the primary supported mod
    path, auto-mounted and active-by-default for new entries."""
    import zipfile
    if not vehicle_dir:
        return
    if os.path.exists(MOD_ZIP):
        os.unlink(MOD_ZIP)
    with zipfile.ZipFile(MOD_ZIP, "w", zipfile.ZIP_DEFLATED) as z:
        for root, _dirs, files in os.walk(vehicle_dir):
            for fn in files:
                full = os.path.join(root, fn)
                rel = os.path.relpath(full, vehicle_dir)
                z.write(full, os.path.join("vehicles", model, rel))


def build_harness_lua(model: str, duration: float, settle: float,
                      max_disp: float) -> str:
    return (HARNESS_LUA_TEMPLATE
            .replace("__MODEL__", model)
            .replace("__SETTLE__", str(settle))
            .replace("__DURATION__", str(duration))
            .replace("__MAXDISP__", str(max_disp)))


def run_test(model: str, vehicle_dir: str | None = None,
             duration: float = 5.0, settle: float = 4.0,
             timeout: float = 240.0, keep_mod: bool = False) -> dict:
    installed = False
    if vehicle_dir:
        install_mod(vehicle_dir, model)
        installed = True

    harness = build_harness_lua(model, duration, settle, 50.0)

    log = tempfile.NamedTemporaryFile(
        prefix="bng_ingame_", suffix=".log", delete=False).name
    with open(log, "w") as lf:
        proc = subprocess.Popen(
            [BINARY, "-nosteam", "-headless", "-level", "gridmap_v2",
             "-lua", harness],
            cwd=GAME, stdout=lf, stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL)

    deadline = time.time() + timeout
    result = None
    jbeam_errors = []
    try:
        while time.time() < deadline:
            time.sleep(2)
            with open(log, errors="replace") as f:
                content = f.read()
            m = re.search(r"HARNESS_RESULT (\{.*\})", content)
            if m:
                try:
                    result = json.loads(m.group(1))
                except ValueError:
                    result = {"ok": False, "error": "bad result json"}
                break
            if proc.poll() is not None:
                return {"ok": False,
                        "error": f"game exited early (code {proc.returncode})",
                        "log": log}
    finally:
        if proc.poll() is None:
            proc.send_signal(signal.SIGTERM)
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()

    if installed and not keep_mod and os.path.exists(MOD_ZIP):
        os.unlink(MOD_ZIP)

    if result is None:
        return {"ok": False, "error": "timeout waiting for result", "log": log}

    with open(log, errors="replace") as f:
        for line in f:
            if "|E|" in line and ("jbeam" in line.lower()
                                  or "beam" in line.lower()):
                jbeam_errors.append(line.strip()[:160])
    result["jbeam_log_errors"] = jbeam_errors[:10]
    result["log"] = log
    if jbeam_errors:
        result["ok"] = False
    return result


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--vehicle-dir")
    ap.add_argument("--duration", type=float, default=5.0)
    ap.add_argument("--keep-mod", action="store_true",
                    help="keep the test zip in the userpath mods folder")
    args = ap.parse_args()
    res = run_test(args.model, args.vehicle_dir, duration=args.duration,
                   keep_mod=args.keep_mod)
    print(json.dumps(res, indent=2)[:2000])
    return 0 if res.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
