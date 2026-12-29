"""Shipping rate calculation.

The public API is re-exported here; the submodules are implementation detail.
"""

from shipping._rates import quote, cheapest
from shipping.parcel import Parcel, ParcelTooHeavy

__all__ = ["Parcel", "ParcelTooHeavy", "quote", "cheapest", "VERSION"]

VERSION = "2.1.0"
