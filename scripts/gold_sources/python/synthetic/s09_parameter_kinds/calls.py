"""Functions that use every kind of Python parameter."""

from collections.abc import Callable
from typing import Any


def clamp(value: float, /, low: float = 0.0, high: float = 1.0) -> float:
    """Limit `value` to the range [low, high]. `value` is positional-only."""
    return max(low, min(high, value))


def join_path(*parts: str, sep: str = "/") -> str:
    """Join path parts with exactly one separator between them."""
    return sep.join(part.strip(sep) for part in parts if part)


def build_query(base: str, /, **params: str | int | None) -> str:
    """Append query parameters to a URL, skipping those that are None.

    Example:
        ``build_query("/search", q="cats", page=2)`` gives
        ``"/search?q=cats&page=2"``.
    """
    pairs = [f"{key}={value}" for key, value in params.items() if value is not None]
    return base + ("?" + "&".join(pairs) if pairs else "")


def call_with_timeout(
    func: Callable[..., Any],
    *args: Any,
    timeout: float,
    default: Any = None,
    **kwargs: Any,
) -> Any:
    """Call `func(*args, **kwargs)` in a thread, giving up after `timeout` seconds.

    Returns `default` on timeout; the thread is left to finish on its own.
    `timeout` is keyword-only and required.
    """
    from concurrent.futures import ThreadPoolExecutor, TimeoutError

    executor = ThreadPoolExecutor(max_workers=1)
    future = executor.submit(func, *args, **kwargs)
    try:
        return future.result(timeout=timeout)
    except TimeoutError:
        return default
    finally:
        executor.shutdown(wait=False)


def configure(*, verbose: bool = False, retries: int = 3, name: str) -> dict[str, object]:
    """Return a settings dict. Every parameter is keyword-only; `name` is required."""
    return {"verbose": verbose, "retries": retries, "name": name}


def first(iterable, default=None, *, key=None):
    """The first item (for which `key(item)` is true, if `key` is given), else `default`."""
    for item in iterable:
        if key is None or key(item):
            return item
    return default
