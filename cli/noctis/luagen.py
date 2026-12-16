"""Render plain data as a Lua table. Only data leaves this module, never code."""
import math

_ESCAPES = {'"': '\\"', "\\": "\\\\", "\n": "\\n", "\r": "\\r", "\t": "\\t"}
_KEYWORDS = frozenset("and break do else elseif end false for function global goto if in local nil not or repeat return then true until while".split())


def quote(text):
    parts = []
    for char in text:
        if char in _ESCAPES:
            parts.append(_ESCAPES[char])
        elif ord(char) < 32 or ord(char) == 127:
            parts.append(f"\\{ord(char):03d}")
        else:
            parts.append(char)
    return '"' + "".join(parts) + '"'


def _key(key):
    if key.isascii() and key.isidentifier() and key not in _KEYWORDS:
        return key
    return f"[{quote(key)}]"


def value(item, indent=0):
    pad = "  " * (indent + 1)
    if item is None:
        return "nil"
    if isinstance(item, bool):
        return "true" if item else "false"
    if isinstance(item, int):
        return str(item)
    if isinstance(item, float):
        if not math.isfinite(item):
            raise ValueError("non-finite number")
        return repr(item)
    if isinstance(item, str):
        return quote(item)
    if isinstance(item, dict):
        rows = [f"{pad}{_key(str(key))} = {value(entry, indent + 1)},\n" for key, entry in item.items() if entry is not None]
    elif isinstance(item, (list, tuple)):
        rows = [f"{pad}{value(entry, indent + 1)},\n" for entry in item]
    else:
        raise TypeError(f"cannot render {type(item).__name__}")
    return "{\n" + "".join(rows) + "  " * indent + "}" if rows else "{}"


def module(document, comment):
    lines = "".join(f"-- {line}\n" for line in comment.splitlines())
    return f"{lines}return {value(document)}\n"
