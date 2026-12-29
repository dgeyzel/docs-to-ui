"""Record types for an address book: NamedTuple, TypedDict and a dataclass."""

from dataclasses import dataclass
from typing import NamedTuple, NotRequired, TypedDict


class Point(NamedTuple):
    """A latitude/longitude pair in decimal degrees."""

    lat: float
    lon: float
    label: str = ""


class AddressDict(TypedDict):
    """An address as it appears in JSON exports."""

    street: str
    city: str
    postcode: str
    country: NotRequired[str]


class ContactDict(TypedDict, total=False):
    """A contact in JSON; every key is optional."""

    name: str
    email: str
    phones: list[str]
    address: AddressDict


@dataclass(frozen=True, kw_only=True)
class Contact:
    """A contact with keyword-only construction."""

    name: str
    email: str | None = None
    location: Point | None = None

    def to_dict(self) -> ContactDict:
        """Export as a ContactDict, leaving out empty fields."""
        result: ContactDict = {"name": self.name}
        if self.email:
            result["email"] = self.email
        return result

    @classmethod
    def from_dict(cls, data: ContactDict) -> "Contact":
        """Build a contact from a ContactDict. A missing name becomes ``"(unnamed)"``."""
        return cls(name=data.get("name", "(unnamed)"), email=data.get("email"))


def nearest(points: list[Point], target: Point) -> Point | None:
    """The point closest to `target` by squared degree distance, or None if empty."""
    return min(
        points,
        key=lambda p: (p.lat - target.lat) ** 2 + (p.lon - target.lon) ** 2,
        default=None,
    )
