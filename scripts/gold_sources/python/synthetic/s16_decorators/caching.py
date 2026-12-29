"""Decorators for caching, timing and retrying functions."""

import functools
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import ParamSpec, TypeVar

P = ParamSpec("P")
R = TypeVar("R")


def timed(func: Callable[P, R]) -> Callable[P, R]:
    """Record how long each call takes in ``func.last_duration`` (seconds)."""

    @functools.wraps(func)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
        start = time.perf_counter()
        try:
            return func(*args, **kwargs)
        finally:
            wrapper.last_duration = time.perf_counter() - start  # type: ignore[attr-defined]

    return wrapper


def ttl_cache(seconds: float = 60.0, maxsize: int = 128) -> Callable[[Callable[P, R]], Callable[P, R]]:
    """Cache results for `seconds`, keeping at most `maxsize` entries.

    Arguments must be hashable. Use as ``@ttl_cache(seconds=5)``.
    """

    def decorate(func: Callable[P, R]) -> Callable[P, R]:
        cache: dict[object, tuple[float, R]] = {}

        @functools.wraps(func)
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
            key = (args, tuple(sorted(kwargs.items())))
            now = time.monotonic()
            if key in cache and now - cache[key][0] < seconds:
                return cache[key][1]
            if len(cache) >= maxsize:
                cache.pop(next(iter(cache)))
            result = func(*args, **kwargs)
            cache[key] = (now, result)
            return result

        return wrapper

    return decorate


@functools.cache
def fibonacci(n: int) -> int:
    """The n-th Fibonacci number, memoized forever."""
    return n if n < 2 else fibonacci(n - 1) + fibonacci(n - 2)


@contextmanager
def stopwatch(label: str = "block") -> Iterator[dict[str, float]]:
    """Time a ``with`` block. The yielded dict gets an ``elapsed`` key on exit."""
    result: dict[str, float] = {}
    start = time.perf_counter()
    try:
        yield result
    finally:
        result["elapsed"] = time.perf_counter() - start
