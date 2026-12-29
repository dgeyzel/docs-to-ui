"""The Image type."""


class Image:
    """A greyscale image.

    Args:
        pixels: Rows of grey levels from 0 (black) to 255 (white).
    """

    def __init__(self, pixels: list[list[int]]) -> None:
        self.pixels = pixels

    @property
    def size(self) -> tuple[int, int]:
        """(width, height) in pixels."""
        return (len(self.pixels[0]) if self.pixels else 0, len(self.pixels))

    @classmethod
    def blank(cls, width: int, height: int, level: int = 0) -> "Image":
        """An image filled with one grey level."""
        return cls([[level] * width for _ in range(height)])
