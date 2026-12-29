"""Parcels and their size limits."""

from dataclasses import dataclass

MAX_WEIGHT_KG = 30.0


class ParcelTooHeavy(ValueError):
    """The parcel exceeds the carrier weight limit."""


@dataclass(frozen=True)
class Parcel:
    """A box to ship. Dimensions are in centimetres, weight in kilograms."""

    length: float
    width: float
    height: float
    weight: float

    def __post_init__(self) -> None:
        if self.weight > MAX_WEIGHT_KG:
            raise ParcelTooHeavy(f"{self.weight} kg is over {MAX_WEIGHT_KG} kg")

    def volumetric_weight(self, divisor: int = 5000) -> float:
        """Weight carriers charge by volume: L x W x H / divisor."""
        return self.length * self.width * self.height / divisor

    def billable_weight(self) -> float:
        """The larger of the actual and volumetric weights."""
        return max(self.weight, self.volumetric_weight())
