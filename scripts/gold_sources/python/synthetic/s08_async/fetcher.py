"""Rate-limited asynchronous work with asyncio."""

import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable, Iterable
from typing import TypeVar

T = TypeVar("T")


class RateLimiter:
    """Allow at most `rate` acquisitions per `per` seconds.

    Use it as an async context manager::

        limiter = RateLimiter(rate=5, per=1.0)
        async with limiter:
            await do_request()
    """

    def __init__(self, rate: int, per: float = 1.0) -> None:
        self.rate = rate
        self.per = per
        self._semaphore = asyncio.Semaphore(rate)

    async def __aenter__(self) -> "RateLimiter":
        await self._semaphore.acquire()
        return self

    async def __aexit__(self, *exc_info: object) -> None:
        asyncio.get_running_loop().call_later(self.per, self._semaphore.release)

    async def run(self, func: Callable[[], Awaitable[T]]) -> T:
        """Await `func()` once a slot is free."""
        async with self:
            return await func()


async def gather_limited(
    tasks: Iterable[Callable[[], Awaitable[T]]], *, limit: int = 10
) -> list[T]:
    """Run task factories concurrently, at most `limit` at a time.

    Results come back in the order the tasks were given. The first
    exception cancels the remaining tasks and is re-raised.
    """
    semaphore = asyncio.Semaphore(limit)

    async def one(factory: Callable[[], Awaitable[T]]) -> T:
        async with semaphore:
            return await factory()

    async with asyncio.TaskGroup() as group:
        running = [group.create_task(one(task)) for task in tasks]
    return [task.result() for task in running]


async def retry(
    func: Callable[[], Awaitable[T]], attempts: int = 3, backoff: float = 0.5
) -> T:
    """Await `func()`, retrying failures with exponential backoff.

    Waits `backoff`, then twice that, and so on between attempts. The last
    failure is re-raised.
    """
    for attempt in range(attempts - 1):
        try:
            return await func()
        except Exception:
            await asyncio.sleep(backoff * 2**attempt)
    return await func()


async def ticker(interval: float, count: int | None = None) -> AsyncIterator[int]:
    """Yield 0, 1, 2, ... every `interval` seconds, forever or `count` times."""
    n = 0
    while count is None or n < count:
        yield n
        n += 1
        await asyncio.sleep(interval)
