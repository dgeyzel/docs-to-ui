"""Plain-text PGM (P2) files."""

from ..image import Image


def write_pgm(image: Image, *, comment: str | None = None) -> str:
    """Serialize an image as a P2 PGM document with max value 255."""
    width, height = image.size
    header = ["P2"] + ([f"# {comment}"] if comment else []) + [f"{width} {height}", "255"]
    body = [" ".join(str(v) for v in row) for row in image.pixels]
    return "\n".join(header + body) + "\n"


def read_pgm(text: str) -> Image:
    """Parse a P2 PGM document, ignoring comments.

    Raises:
        ValueError: The document is not P2, or the pixel count is wrong.
    """
    tokens = [t for line in text.splitlines() if not line.startswith("#") for t in line.split()]
    if not tokens or tokens[0] != "P2":
        raise ValueError("not a P2 PGM file")
    width, height = int(tokens[1]), int(tokens[2])
    values = [int(t) for t in tokens[4:]]
    if len(values) != width * height:
        raise ValueError("pixel count does not match the size")
    return Image([values[r * width : (r + 1) * width] for r in range(height)])
