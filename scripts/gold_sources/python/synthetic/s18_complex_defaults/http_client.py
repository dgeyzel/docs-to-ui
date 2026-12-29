"""A configurable HTTP client whose defaults are worth documenting."""

import enum
import os
from collections.abc import Callable, Mapping
from datetime import timedelta

DEFAULT_TIMEOUT = 10.0
RETRY_STATUSES = frozenset({429, 502, 503, 504})


class Backoff(enum.Enum):
    """How the wait between retries grows."""

    CONSTANT = "constant"
    LINEAR = "linear"
    EXPONENTIAL = "exponential"


class Client:
    """An HTTP client configuration.

    Args:
        base_url: Prefix for relative URLs. Defaults to the ``API_URL``
            environment variable at construction time, or ``http://localhost``.
        timeout: Seconds before a request is abandoned.
        retries: Attempts after the first one.
        retry_on: Status codes that trigger a retry.
        backoff: How the delay grows between retries.
        headers: Extra headers sent with every request.
        user_agent: Value of the User-Agent header.
        max_age: How long cached responses stay fresh.
        on_error: Called with each failed status code.
    """

    def __init__(
        self,
        base_url: str | None = None,
        *,
        timeout: float = DEFAULT_TIMEOUT,
        retries: int = 2,
        retry_on: frozenset[int] = RETRY_STATUSES,
        backoff: Backoff = Backoff.EXPONENTIAL,
        headers: Mapping[str, str] = {},
        user_agent: str = "acme-client/1.0 (+https://example.com)",
        max_age: timedelta = timedelta(minutes=5),
        on_error: Callable[[int], None] = lambda status: None,
    ) -> None:
        self.base_url = base_url or os.environ.get("API_URL", "http://localhost")
        self.timeout = timeout
        self.retries = retries
        self.retry_on = retry_on
        self.backoff = backoff
        self.headers = dict(headers)
        self.user_agent = user_agent
        self.max_age = max_age
        self.on_error = on_error

    def delays(self, base: float = 0.5, cap: float = 30.0) -> list[float]:
        """The wait before each retry, in seconds, never more than `cap`."""
        if self.backoff is Backoff.CONSTANT:
            raw = [base] * self.retries
        elif self.backoff is Backoff.LINEAR:
            raw = [base * (n + 1) for n in range(self.retries)]
        else:
            raw = [base * 2**n for n in range(self.retries)]
        return [min(d, cap) for d in raw]


def url_join(base: str, path: str = "", params: dict[str, str] | None = None, *, sep: str = "/") -> str:
    """Join a base URL and a path, then append `params` as a query string."""
    url = base.rstrip(sep) + sep + path.lstrip(sep) if path else base
    if params:
        url += "?" + "&".join(f"{k}={v}" for k, v in sorted(params.items()))
    return url
