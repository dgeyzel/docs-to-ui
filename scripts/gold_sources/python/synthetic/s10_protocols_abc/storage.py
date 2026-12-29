"""Storage backends: a Protocol for readers and an ABC for full stores."""

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Protocol, runtime_checkable


@runtime_checkable
class Readable(Protocol):
    """Anything that can return bytes for a key."""

    def read(self, key: str) -> bytes:
        """Return the bytes stored under `key`, or raise KeyError."""
        ...


class Store(ABC):
    """Base class for key-value byte stores."""

    @abstractmethod
    def read(self, key: str) -> bytes:
        """Return the bytes stored under `key`.

        Raises:
            KeyError: Nothing is stored under `key`.
        """

    @abstractmethod
    def write(self, key: str, data: bytes) -> None:
        """Store `data` under `key`, replacing any previous value."""

    @abstractmethod
    def delete(self, key: str) -> bool:
        """Remove `key`. Returns whether anything was removed."""

    def exists(self, key: str) -> bool:
        """Whether `key` is stored. Subclasses may override with a cheaper check."""
        try:
            self.read(key)
        except KeyError:
            return False
        return True


class MemoryStore(Store):
    """A store backed by a dict; data is lost when the process exits."""

    def __init__(self) -> None:
        self._data: dict[str, bytes] = {}

    def read(self, key: str) -> bytes:
        return self._data[key]

    def write(self, key: str, data: bytes) -> None:
        self._data[key] = data

    def delete(self, key: str) -> bool:
        return self._data.pop(key, None) is not None


class DirectoryStore(Store):
    """A store that keeps each key as a file in one directory.

    Args:
        root: The directory. It is created if missing.
    """

    def __init__(self, root: Path) -> None:
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        if "/" in key or key.startswith("."):
            raise ValueError(f"invalid key {key!r}")
        return self.root / key

    def read(self, key: str) -> bytes:
        try:
            return self._path(key).read_bytes()
        except FileNotFoundError:
            raise KeyError(key) from None

    def write(self, key: str, data: bytes) -> None:
        self._path(key).write_bytes(data)

    def delete(self, key: str) -> bool:
        try:
            self._path(key).unlink()
        except FileNotFoundError:
            return False
        return True

    def exists(self, key: str) -> bool:
        return self._path(key).exists()
