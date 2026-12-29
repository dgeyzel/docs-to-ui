"""Order states and the errors raised when a transition is not allowed."""

from enum import IntEnum, StrEnum, auto


class OrderStatus(StrEnum):
    """Where an order is in its life cycle."""

    PENDING = auto()
    PAID = auto()
    SHIPPED = auto()
    DELIVERED = auto()
    CANCELLED = auto()

    @property
    def is_final(self) -> bool:
        """Whether no further transition is possible."""
        return self in {OrderStatus.DELIVERED, OrderStatus.CANCELLED}


class Priority(IntEnum):
    """Fulfilment priority; higher numbers ship first."""

    LOW = 1
    NORMAL = 5
    HIGH = 10


ALLOWED = {
    OrderStatus.PENDING: {OrderStatus.PAID, OrderStatus.CANCELLED},
    OrderStatus.PAID: {OrderStatus.SHIPPED, OrderStatus.CANCELLED},
    OrderStatus.SHIPPED: {OrderStatus.DELIVERED},
}


class OrderError(Exception):
    """Base class for order errors."""


class InvalidTransition(OrderError):
    """A status change that the order workflow does not allow.

    Args:
        current: The order's status now.
        requested: The status that was asked for.
    """

    def __init__(self, current: OrderStatus, requested: OrderStatus) -> None:
        super().__init__(f"cannot move from {current} to {requested}")
        self.current = current
        self.requested = requested


class OrderNotFound(OrderError, LookupError):
    """No order has the given ID."""


def transition(current: OrderStatus, requested: OrderStatus) -> OrderStatus:
    """Validate a status change and return the new status.

    Raises:
        InvalidTransition: `requested` is not reachable from `current`.
    """
    if requested not in ALLOWED.get(current, set()):
        raise InvalidTransition(current, requested)
    return requested


def next_statuses(current: OrderStatus) -> list[OrderStatus]:
    """The statuses reachable from `current`, in definition order."""
    allowed = ALLOWED.get(current, set())
    return [status for status in OrderStatus if status in allowed]
