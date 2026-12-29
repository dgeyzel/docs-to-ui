"""Text layout helpers. Only the names in __all__ are public API."""

__all__ = ["center", "columns"]


def center(text: str, width: int, fill: str = " ") -> str:
    """Center `text` in a field of `width` characters, padding with `fill`."""
    return text.center(width, fill)


def columns(words: list[str], count: int = 2, gap: int = 2) -> str:
    """Lay words out in `count` columns, filled top to bottom.

    Each column is as wide as its longest word, followed by `gap` spaces.
    """
    rows = -(-len(words) // count)
    cols = [words[i * rows : (i + 1) * rows] for i in range(count)]
    widths = [max((len(w) for w in col), default=0) for col in cols]
    lines = []
    for r in range(rows):
        cells = [col[r].ljust(widths[c]) for c, col in enumerate(cols) if r < len(col)]
        lines.append((" " * gap).join(cells).rstrip())
    return "\n".join(lines)


def ellipsize(text: str, width: int) -> str:
    """Public-looking, but not exported: cut `text` to `width` with an ellipsis."""
    return text if len(text) <= width else text[: width - 1] + "…"


def visible_width(text: str) -> int:
    """Not exported either: length ignoring ANSI escape sequences."""
    import re

    return len(re.sub(r"\x1b\[[0-9;]*m", "", text))
