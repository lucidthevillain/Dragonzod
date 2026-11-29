"""RetryPolicy and CircuitBreaker — sync and async, with backoff+jitter composed."""

from __future__ import annotations

import asyncio
import functools
import random
import time
from dataclasses import dataclass, field
from typing import Awaitable, Callable, TypeVar

from .backoff import Backoff, ExponentialBackoff
from .jitter import FullJitter, Jitter

T = TypeVar("T")


class CircuitOpenError(RuntimeError):
    """Raised when a call is rejected because the circuit is open."""


@dataclass
class RetryPolicy:
    max_attempts: int = 5
    backoff: Backoff = field(default_factory=ExponentialBackoff)
    jitter: Jitter = field(default_factory=FullJitter)
    retry_on: tuple[type[BaseException], ...] = (Exception,)
    give_up_on: tuple[type[BaseException], ...] = ()
    rng: random.Random = field(default_factory=random.Random)

    def _next_delay(self, attempt: int, previous: float) -> float:
        base = self.backoff.delay(attempt, self.rng)
        return self.jitter.apply(base, previous, self.rng)

    def call(self, fn: Callable[[], T]) -> T:
        previous = 0.0
        for attempt in range(self.max_attempts):
            try:
                return fn()
            except self.give_up_on:
                raise
            except self.retry_on:
                if attempt == self.max_attempts - 1:
                    raise
                d = self._next_delay(attempt, previous)
                previous = d
                time.sleep(d)
        raise RuntimeError("unreachable")

    async def call_async(self, fn: Callable[[], Awaitable[T]]) -> T:
        previous = 0.0
        for attempt in range(self.max_attempts):
            try:
                return await fn()
            except self.give_up_on:
                raise
            except self.retry_on:
                if attempt == self.max_attempts - 1:
                    raise
                d = self._next_delay(attempt, previous)
                previous = d
                await asyncio.sleep(d)
        raise RuntimeError("unreachable")


class CircuitBreaker:
    """Simple failure-threshold breaker with half-open probe."""

    def __init__(
        self,
        failure_threshold: int = 5,
        recovery_timeout: float = 30.0,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self._clock = clock
        self._failures = 0
        self._opened_at: float | None = None

    def _is_open(self) -> bool:
        if self._opened_at is None:
            return False
        return (self._clock() - self._opened_at) < self.recovery_timeout

    def record_success(self) -> None:
        self._failures = 0
        self._opened_at = None

    def record_failure(self) -> None:
        self._failures += 1
        if self._failures >= self.failure_threshold:
            self._opened_at = self._clock()

    def call(self, fn: Callable[[], T]) -> T:
        if self._is_open():
            raise CircuitOpenError("circuit is open")
        try:
            result = fn()
        except Exception:
            self.record_failure()
            raise
        self.record_success()
        return result


def retry(
    max_attempts: int = 5,
    backoff: Backoff | None = None,
    jitter: Jitter | None = None,
    retry_on: tuple[type[BaseException], ...] = (Exception,),
) -> Callable:
    """Decorator form. Wraps sync functions; use RetryPolicy.call_async for async."""

    policy = RetryPolicy(
        max_attempts=max_attempts,
        backoff=backoff or ExponentialBackoff(),
        jitter=jitter or FullJitter(),
        retry_on=retry_on,
    )

    def wrap(fn: Callable[[], T]) -> Callable[[], T]:
        @functools.wraps(fn)
        def inner() -> T:
            return policy.call(fn)

        return inner

    return wrap
