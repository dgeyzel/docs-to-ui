"""Per-pixel filters."""

from ..image import Image


def invert(image: Image) -> Image:
    """Swap dark and light: each level v becomes 255 - v."""
    return Image([[255 - v for v in row] for row in image.pixels])


def threshold(image: Image, cutoff: int = 128) -> Image:
    """Make every pixel black or white; levels at or above `cutoff` become white."""
    return Image([[255 if v >= cutoff else 0 for v in row] for row in image.pixels])
