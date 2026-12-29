from collections import Counter
from dataclasses import dataclass, field


@dataclass
class Item:
    sku: str
    name: str
    price_cents: int
    tags: list[str] = field(default_factory=list)


class Inventory:
    def __init__(self, low_stock_threshold: int = 5) -> None:
        self.low_stock_threshold = low_stock_threshold
        self._items: dict[str, Item] = {}
        self._counts: Counter[str] = Counter()

    def add(self, item: Item, quantity: int = 1) -> None:
        self._items[item.sku] = item
        self._counts[item.sku] += quantity

    def remove(self, sku: str, quantity: int = 1) -> int:
        if self._counts[sku] < quantity:
            raise ValueError(f"only {self._counts[sku]} of {sku} in stock")
        self._counts[sku] -= quantity
        return self._counts[sku]

    def quantity(self, sku: str) -> int:
        return self._counts[sku]

    def low_stock(self) -> list[Item]:
        return [
            self._items[sku]
            for sku, count in self._counts.items()
            if count <= self.low_stock_threshold
        ]

    def total_value_cents(self) -> int:
        return sum(self._items[sku].price_cents * n for sku, n in self._counts.items())


def parse_sku(raw: str, *, prefix: str = "SKU-") -> str:
    cleaned = raw.strip().upper()
    if not cleaned.startswith(prefix):
        cleaned = prefix + cleaned
    return cleaned


def merge(*inventories: Inventory) -> Inventory:
    merged = Inventory()
    for inventory in inventories:
        for sku, item in inventory._items.items():
            merged.add(item, inventory.quantity(sku))
    return merged
