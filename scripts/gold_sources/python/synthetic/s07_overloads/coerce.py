"""Converting loosely typed configuration values."""

from typing import Literal, overload


@overload
def to_bool(value: str) -> bool: ...
@overload
def to_bool(value: str, default: bool) -> bool: ...
@overload
def to_bool(value: None, default: bool) -> bool: ...


def to_bool(value: str | None, default: bool = False) -> bool:
    """Interpret yes/no style text as a boolean.

    Accepts ``1/0``, ``true/false``, ``yes/no`` and ``on/off`` in any case.
    ``None`` or an empty string gives `default`.

    Raises:
        ValueError: The text is not one of the accepted words.
    """
    if value is None or value.strip() == "":
        return default
    text = value.strip().lower()
    if text in {"1", "true", "yes", "on"}:
        return True
    if text in {"0", "false", "no", "off"}:
        return False
    raise ValueError(f"not a boolean: {value!r}")


@overload
def to_list(value: str, *, as_int: Literal[False] = ...) -> list[str]: ...
@overload
def to_list(value: str, *, as_int: Literal[True]) -> list[int]: ...


def to_list(value: str, *, as_int: bool = False, sep: str = ",") -> list[str] | list[int]:
    """Split comma-separated text into a list, dropping blanks.

    Args:
        value: The text, for example ``"a, b,,c"``.
        as_int: Convert every item to ``int``.
        sep: The separator.
    """
    items = [part.strip() for part in value.split(sep) if part.strip()]
    if as_int:
        return [int(item) for item in items]
    return items


def to_seconds(value: str) -> int:
    """Read a duration like ``"90"``, ``"15m"``, ``"2h"`` or ``"1d"`` as seconds."""
    units = {"s": 1, "m": 60, "h": 3600, "d": 86400}
    text = value.strip().lower()
    if text and text[-1] in units:
        return int(text[:-1]) * units[text[-1]]
    return int(text)
