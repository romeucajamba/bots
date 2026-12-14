"""Retry with exponential backoff and full jitter, for transient failures only."""

import logging
import random
import time
from collections.abc import Callable

logger = logging.getLogger(__name__)


class TransientError(Exception):
    """A failure worth retrying (timeout, rate limit, 5xx)."""


class PermanentError(Exception):
    """A failure that retrying cannot fix (forbidden, not found, bad request)."""


def retry[T](
    fn: Callable[[], T],
    *,
    max_attempts: int = 3,
    base_delay: float = 0.5,
    max_delay: float = 10.0,
    sleep: Callable[[float], None] = time.sleep,
    rng: Callable[[], float] = random.random,
) -> T:
    """Call ``fn``; retry on TransientError up to ``max_attempts`` total calls.

    Only use for idempotent operations. Any other exception propagates immediately.
    """
    if max_attempts < 1:
        raise ValueError("max_attempts must be >= 1")
    for attempt in range(1, max_attempts + 1):
        try:
            return fn()
        except TransientError:
            if attempt == max_attempts:
                raise
            delay = rng() * min(max_delay, base_delay * 2 ** (attempt - 1))
            logger.warning("transient failure, retrying", extra={"attempt": attempt})
            sleep(delay)
    raise AssertionError("unreachable")
