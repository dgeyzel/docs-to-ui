"""Plane geometry helpers written without type hints."""

import math


def distance(p, q):
    """Return the straight-line distance between two (x, y) points."""
    return math.hypot(q[0] - p[0], q[1] - p[1])


def midpoint(p, q):
    """Return the point halfway between p and q."""
    return ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)


def polygon_area(points, absolute=True):
    """Area of a simple polygon by the shoelace formula.

    The points are visited in order and the polygon is closed automatically.
    With absolute=False the sign tells you the winding: positive for
    counter-clockwise, negative for clockwise.
    """
    total = 0.0
    for (x1, y1), (x2, y2) in zip(points, points[1:] + points[:1]):
        total += x1 * y2 - x2 * y1
    area = total / 2
    return abs(area) if absolute else area


def rotate(point, angle, origin=(0, 0)):
    """Rotate a point counter-clockwise by angle radians around origin."""
    ox, oy = origin
    px, py = point
    cos_a, sin_a = math.cos(angle), math.sin(angle)
    return (
        ox + cos_a * (px - ox) - sin_a * (py - oy),
        oy + sin_a * (px - ox) + cos_a * (py - oy),
    )


class BoundingBox:
    """The smallest axis-aligned rectangle containing some points."""

    def __init__(self, points):
        xs = [p[0] for p in points]
        ys = [p[1] for p in points]
        self.left, self.right = min(xs), max(xs)
        self.bottom, self.top = min(ys), max(ys)

    def width(self):
        """Horizontal size of the box."""
        return self.right - self.left

    def height(self):
        """Vertical size of the box."""
        return self.top - self.bottom

    def contains(self, point, margin=0):
        """Whether point lies inside the box, grown by margin on every side."""
        x, y = point
        return (
            self.left - margin <= x <= self.right + margin
            and self.bottom - margin <= y <= self.top + margin
        )
