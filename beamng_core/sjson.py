"""BeamNG SJSON parser and serializer.

SJSON differs from JSON in that:
- ``//`` and ``/* */`` comments are allowed
- object keys may be unquoted
- ``=`` may be used instead of ``:``
- commas are optional everywhere (objects and arrays)
- a file may omit the root curly braces (implicit root object)
- ``Infinity``/``NaN`` and the token ``FLT_MAX`` appear as numbers
"""

from __future__ import annotations

import json
import math

_WHITESPACE = " \t\r\n,"
_IDENT_CHARS = set(
    "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_$."
)


class SJsonError(ValueError):
    pass


def _skip_ws(text: str, i: int) -> int:
    n = len(text)
    while i < n:
        c = text[i]
        if c in _WHITESPACE:
            i += 1
        elif c == "/" and i + 1 < n:
            nxt = text[i + 1]
            if nxt == "/":
                end = text.find("\n", i + 2)
                i = n if end == -1 else end + 1
            elif nxt == "*":
                end = text.find("*/", i + 2)
                if end == -1:
                    raise SJsonError(f"unterminated comment at offset {i}")
                i = end + 2
            else:
                break
        else:
            break
    return i


def _read_string(text: str, i: int, quote: str) -> tuple[str, int]:
    n = len(text)
    j = i + 1
    buf = []
    while j < n:
        c = text[j]
        if c == "\\" and j + 1 < n:
            nxt = text[j + 1]
            esc = {"n": "\n", "t": "\t", "r": "\r", '"': '"', "'": "'",
                   "\\": "\\", "/": "/", "b": "\b", "f": "\f"}
            if nxt == "u":
                buf.append(chr(int(text[j + 2:j + 6], 16)))
                j += 6
                continue
            buf.append(esc.get(nxt, nxt))
            j += 2
            continue
        if c == quote:
            return "".join(buf), j + 1
        buf.append(c)
        j += 1
    raise SJsonError(f"unterminated string at offset {i}")


def _read_bare(text: str, i: int) -> tuple[str, int]:
    """Read an unquoted token (key or value). Stops at structural chars."""
    j = i
    n = len(text)
    while j < n and text[j] not in "{}[]:=, \t\r\n/'\"":
        j += 1
    return text[i:j], j


def _to_number(tok: str):
    if tok in ("FLT_MAX", "Infinity", "+Infinity"):
        return math.inf
    if tok in ("-Infinity",):
        return -math.inf
    if tok == "NaN":
        return math.nan
    try:
        return int(tok)
    except ValueError:
        pass
    try:
        return float(tok)
    except ValueError:
        pass
    return None


class _Parser:
    def __init__(self, text: str):
        self.text = text
        self.n = len(text)

    def parse(self, implicit_root: bool = True) -> dict:
        i = _skip_ws(self.text, 0)
        if i < self.n and self.text[i] == "{":
            obj, i = self._object(i)
            i = _skip_ws(self.text, i)
            # tolerate stray '}' at EOF - real-world jbeam files have them
            while i < self.n and self.text[i] == "}":
                i = _skip_ws(self.text, i + 1)
            if i != self.n:
                raise SJsonError(f"trailing data at offset {i}")
            return obj
        if implicit_root:
            return self._object_body(i, implicit=True)[0]
        raise SJsonError("expected '{' at offset 0")

    def _value(self, i: int):
        i = _skip_ws(self.text, i)
        if i >= self.n:
            raise SJsonError("unexpected end of input")
        c = self.text[i]
        if c == "{":
            return self._object(i)
        if c == "[":
            return self._array(i)
        if c in "\"'":
            return _read_string(self.text, i, c)
        tok, i = _read_bare(self.text, i)
        if tok == "true":
            return True, i
        if tok == "false":
            return False, i
        if tok == "null":
            return None, i
        num = _to_number(tok)
        if num is not None:
            return num, i
        if tok == "":
            raise SJsonError(f"unexpected character {self.text[i]!r} at offset {i}")
        return tok, i

    def _object(self, i: int) -> tuple[dict, int]:
        # self.text[i] == '{'
        return self._object_body(i + 1, implicit=False)

    def _object_body(self, i: int, implicit: bool) -> tuple[dict, int]:
        out = {}
        while True:
            i = _skip_ws(self.text, i)
            if i >= self.n:
                if implicit:
                    return out, i
                raise SJsonError("unterminated object")
            if self.text[i] == "}":
                if implicit:
                    raise SJsonError(f"unexpected '}}' at offset {i}")
                return out, i + 1
            c = self.text[i]
            if c in "\"'":
                key, i = _read_string(self.text, i, c)
            else:
                key, i = _read_bare(self.text, i)
                if key == "":
                    raise SJsonError(
                        f"expected key at offset {i}, got {c!r}")
            i = _skip_ws(self.text, i)
            if i < self.n and self.text[i] in ":=":
                i += 1
            # separator optional: a key may be followed directly by a value
            val, i = self._value(i)
            out[key] = val

    def _array(self, i: int) -> tuple[list, int]:
        # self.text[i] == '['
        i += 1
        out = []
        while True:
            i = _skip_ws(self.text, i)
            if i >= self.n:
                raise SJsonError("unterminated array")
            if self.text[i] == "]":
                return out, i + 1
            val, i = self._value(i)
            out.append(val)


def loads(text: str) -> dict:
    return _Parser(text).parse()


def load(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return loads(f.read())


def _dump_scalar(v, out):
    if isinstance(v, bool):
        out.append("true" if v else "false")
    elif v is None:
        out.append("null")
    elif isinstance(v, float):
        if math.isinf(v):
            out.append("FLT_MAX" if v > 0 else "-Infinity")
        elif math.isnan(v):
            out.append("NaN")
        else:
            out.append(repr(v))
    elif isinstance(v, (int,)):
        out.append(str(v))
    else:
        out.append(json.dumps(str(v)))


def dumps(data: dict, indent: int = 2) -> str:
    """Serialize as SJSON. Table-style sections (lists of lists) are kept
    compact; everything else uses standard indentation."""
    out = []
    _dump_obj(data, 0, out, indent)
    return "".join(out)


def _pad(level: int, indent: int) -> str:
    return " " * (level * indent)


def _is_table(v) -> bool:
    return (
        isinstance(v, list)
        and len(v) > 0
        and all(isinstance(r, list) for r in v)
        and any(not isinstance(x, (dict, list)) for r in v[:1] for x in r)
    )


def _dump_obj(obj: dict, level: int, out: list, indent: int):
    out.append("{\n")
    items = list(obj.items())
    for k, v in items:
        out.append(_pad(level + 1, indent))
        out.append(json.dumps(str(k)))
        out.append(": ")
        _dump_val(v, level + 1, out, indent)
        out.append(",\n")
    out.append(_pad(level, indent))
    out.append("}")


def _dump_val(v, level: int, out: list, indent: int):
    if isinstance(v, dict):
        _dump_obj(v, level, out, indent)
    elif isinstance(v, list):
        if _is_table(v):
            out.append("[\n")
            for row in v:
                out.append(_pad(level + 1, indent))
                out.append("[")
                _dump_row(row, out)
                out.append("],\n")
            out.append(_pad(level, indent))
            out.append("]")
        elif v and all(isinstance(x, dict) for x in v):
            out.append("[\n")
            for x in v:
                out.append(_pad(level + 1, indent))
                _dump_val(x, level + 1, out, indent)
                out.append(",\n")
            out.append(_pad(level, indent))
            out.append("]")
        else:
            out.append("[")
            for i, x in enumerate(v):
                if i:
                    out.append(", ")
                _dump_val(x, level, out, indent)
            out.append("]")
    else:
        _dump_scalar(v, out)


def _dump_row(row: list, out: list):
    for i, x in enumerate(row):
        if i:
            out.append(", ")
        _dump_val(x, 0, out, 2)


def dump(data: dict, path: str, indent: int = 2) -> None:
    with open(path, "w", encoding="utf-8") as f:
        f.write(dumps(data, indent))
        f.write("\n")
