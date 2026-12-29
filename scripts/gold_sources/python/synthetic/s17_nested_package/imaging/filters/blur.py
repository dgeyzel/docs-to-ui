"""Neighbourhood filters."""

from ..image import Image


def box_blur(image: Image, radius: int = 1) -> Image:
    """Replace each pixel with the mean of the square of side 2*radius+1 around it.

    Pixels near the edge average only the neighbours that exist.
    """
    width, height = image.size
    out = []
    for y in range(height):
        row = []
        for x in range(width):
            window = [
                image.pixels[j][i]
                for j in range(max(0, y - radius), min(height, y + radius + 1))
                for i in range(max(0, x - radius), min(width, x + radius + 1))
            ]
            row.append(sum(window) // len(window))
        out.append(row)
    return Image(out)
