from shipping.parcel import Parcel

RATES = {"ground": (4.0, 0.9), "express": (9.5, 1.6), "overnight": (19.0, 2.8)}


def quote(parcel: Parcel, service: str = "ground") -> float:
    """Price in dollars: a base fee plus a rate per billable kilogram.

    Raises:
        KeyError: `service` is not "ground", "express" or "overnight".
    """
    base, per_kg = RATES[service]
    return round(base + per_kg * parcel.billable_weight(), 2)


def cheapest(parcel: Parcel, services: list[str] | None = None) -> tuple[str, float]:
    """The cheapest service and its price, among `services` (default: all)."""
    names = services or list(RATES)
    return min(((name, quote(parcel, name)) for name in names), key=lambda pair: pair[1])


def _surcharge(zone: int) -> float:
    return 0.0 if zone < 3 else 1.5 * (zone - 2)
