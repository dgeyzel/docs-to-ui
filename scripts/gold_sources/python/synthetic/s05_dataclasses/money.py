"""Money and line items as frozen dataclasses."""

from dataclasses import dataclass, field, replace
from decimal import ROUND_HALF_EVEN, Decimal

CENT = Decimal("0.01")


@dataclass(frozen=True, slots=True)
class Money:
    """An amount in one currency, rounded to cents."""

    amount: Decimal
    currency: str = "USD"

    @classmethod
    def parse(cls, text: str) -> "Money":
        """Read ``"12.50 EUR"`` or ``"12.50"`` (US dollars)."""
        number, _, currency = text.strip().partition(" ")
        return cls(Decimal(number).quantize(CENT), currency or "USD")

    def __add__(self, other: "Money") -> "Money":
        if other.currency != self.currency:
            raise ValueError("cannot add different currencies")
        return Money(self.amount + other.amount, self.currency)

    def scaled(self, factor: Decimal | int) -> "Money":
        """This amount times a factor, rounded half to even."""
        return replace(self, amount=(self.amount * factor).quantize(CENT, ROUND_HALF_EVEN))


@dataclass(frozen=True)
class LineItem:
    """One product on an invoice."""

    description: str
    unit_price: Money
    quantity: int = 1
    tax_rate: Decimal = Decimal("0")

    @property
    def subtotal(self) -> Money:
        """Price times quantity, before tax."""
        return self.unit_price.scaled(self.quantity)

    @property
    def tax(self) -> Money:
        """Tax on the subtotal."""
        return self.subtotal.scaled(self.tax_rate)


@dataclass
class Invoice:
    """A mutable invoice that collects line items."""

    number: str
    items: list[LineItem] = field(default_factory=list)
    notes: str = ""

    def add(self, item: LineItem) -> None:
        """Append a line item."""
        self.items.append(item)

    def total(self) -> Money:
        """Sum of subtotals and taxes. An empty invoice totals 0 USD."""
        result = Money(Decimal("0.00"))
        for item in self.items:
            result = result + item.subtotal + item.tax
        return result
