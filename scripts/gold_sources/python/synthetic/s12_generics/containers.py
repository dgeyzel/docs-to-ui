"""Small generic containers using PEP 695 type parameters."""

from collections.abc import Callable, Iterator


class Stack[T]:
    """A last-in, first-out stack."""

    def __init__(self) -> None:
        self._items: list[T] = []

    def push(self, item: T) -> None:
        """Put an item on top."""
        self._items.append(item)

    def pop(self) -> T:
        """Remove and return the top item.

        Raises:
            IndexError: The stack is empty.
        """
        return self._items.pop()

    def peek(self) -> T | None:
        """The top item without removing it, or None when empty."""
        return self._items[-1] if self._items else None

    def __len__(self) -> int:
        return len(self._items)

    def __iter__(self) -> Iterator[T]:
        return reversed(self._items)


class Result[T, E: Exception]:
    """Either a value or an error, never both."""

    def __init__(self, value: T | None = None, error: E | None = None) -> None:
        if (value is None) == (error is None):
            raise ValueError("give exactly one of value and error")
        self.value = value
        self.error = error

    @property
    def ok(self) -> bool:
        """Whether this result holds a value."""
        return self.error is None

    def unwrap(self) -> T:
        """The value, or raise the stored error."""
        if self.error is not None:
            raise self.error
        assert self.value is not None
        return self.value

    def map[U](self, func: Callable[[T], U]) -> "Result[U, E]":
        """Apply `func` to the value; an error passes through unchanged."""
        if self.error is not None:
            return Result(error=self.error)
        return Result(value=func(self.unwrap()))


type Pair[A, B] = tuple[A, B]


def zip_pairs[A, B](left: list[A], right: list[B], *, strict: bool = True) -> list[Pair[A, B]]:
    """Pair up two lists. With `strict`, unequal lengths raise ValueError."""
    return list(zip(left, right, strict=strict))


def group_by[K, V](items: list[V], key: Callable[[V], K]) -> dict[K, list[V]]:
    """Group items by `key(item)`, keeping the original order within each group."""
    groups: dict[K, list[V]] = {}
    for item in items:
        groups.setdefault(key(item), []).append(item)
    return groups
