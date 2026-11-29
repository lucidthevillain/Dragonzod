"""
jitterback — retry policies with jitter and circuit-breaker primitives.

Zero dependencies. Python 3.9+. Sync and async.
Backoff schedules: ConstantBackoff, LinearBackoff, ExponentialBackoff.
Jitter strategies: NoJitter, FullJitter, UniformJitter, DecorrelatedJitter.
Composition: RetryPolicy (call / call_async), CircuitBreaker, retry decorator.

Jitter follows the AWS Architecture Blog reference:
"Exponential Backoff and Jitter" — Marc Brooker, 2015.
"""

from __future__ import annotations

import asyncio
import functools
import math
import random
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Awaitable, Callable, TypeVar

__version__ = "0.4.2"
__all__ = [
    "Backoff", "ConstantBackoff", "LinearBackoff", "ExponentialBackoff",
    "Jitter", "NoJitter", "FullJitter", "UniformJitter", "DecorrelatedJitter",
    "RetryPolicy", "CircuitBreaker", "CircuitOpenError", "retry",
]

T = TypeVar("T")


# ── Backoff ──────────────────────────────────────────────────────────────

class Backoff(ABC):
    @abstractmethod
    def delay(self, attempt: int, rng: random.Random | None = None) -> float:
        """Seconds to wait before attempt number `attempt` (0-indexed)."""


class ConstantBackoff(Backoff):
    def __init__(self, seconds: float = 1.0) -> None:
        self.seconds = seconds

    def delay(self, attempt: int, rng: random.Random | None = None) -> float:
        return self.seconds


class LinearBackoff(Backoff):
    def __init__(self, step: float = 0.5, cap: float | None = None) -> None:
        self.step = step
        self.cap = cap

    def delay(self, attempt: int, rng: random.Random | None = None) -> float:
        d = self.step * (attempt + 1)
        return min(d, self.cap) if self.cap is not None else d


class ExponentialBackoff(Backoff):
    def __init__(self, base: float = 0.5, factor: float = 2.0, cap: float | None = 30.0) -> None:
        self.base = base
        self.factor = factor
        self.cap = cap

    def delay(self, attempt: int, rng: random.Random | None = None) -> float:
        d = self.base * math.pow(self.factor, attempt)
        return min(d, self.cap) if self.cap is not None else d


# ── Jitter ───────────────────────────────────────────────────────────────

class Jitter(ABC):
    @abstractmethod
    def apply(self, delay: float, previous: float, rng: random.Random) -> float:
        ...


class NoJitter(Jitter):
    def apply(self, delay: float, previous: float, rng: random.Random) -> float:
        return delay


class FullJitter(Jitter):
    """Uniform random in [0, delay] — AWS reference strategy."""
    def apply(self, delay: float, previous: float, rng: random.Random) -> float:
        return rng.uniform(0.0, delay)


class UniformJitter(Jitter):
    """Uniform random in [delay * (1 - ratio), delay]."""
    def __init__(self, ratio: float = 0.5) -> None:
        if not 0.0 <= ratio <= 1.0:
            raise ValueError("ratio must be in [0, 1]")
        self.ratio = ratio

    def apply(self, delay: float, previous: float, rng: random.Random) -> float:
        return rng.uniform(delay * (1.0 - self.ratio), delay)


class DecorrelatedJitter(Jitter):
    """delay = uniform(base, previous * 3), capped. AWS decorrelated jitter."""
    def __init__(self, base: float = 0.5, cap: float = 30.0) -> None:
        self.base = base
        self.cap = cap

    def apply(self, delay: float, previous: float, rng: random.Random) -> float:
        upper = max(self.base, previous * 3.0)
        return min(rng.uniform(self.base, upper), self.cap)


# ── Policy / Breaker / decorator ─────────────────────────────────────────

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
    """Failure-threshold breaker with half-open probe."""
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
) -> Callable[[Callable[[], T]], Callable[[], T]]:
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


# ── Smoke test (run: python jitterback.py) ───────────────────────────────

if __name__ == "__main__":
    import sys

    # 1. Retry eventually succeeds
    hits = {"n": 0}
    def flaky():
        hits["n"] += 1
        if hits["n"] < 3:
            raise ValueError("boom")
        return "ok"

    p = RetryPolicy(max_attempts=5, backoff=ConstantBackoff(0.0), jitter=NoJitter())
    assert p.call(flaky) == "ok" and hits["n"] == 3

    # 2. Exhaustion raises
    p2 = RetryPolicy(max_attempts=2, backoff=ConstantBackoff(0.0), jitter=NoJitter())
    try:
        p2.call(lambda: (_ for _ in ()).throw(ValueError("x")))
        raise SystemExit("expected ValueError")
    except ValueError:
        pass

    # 3. Jitter bounds
    rng = random.Random(42)
    for _ in range(1000):
        v = FullJitter().apply(10.0, 0.0, rng)
        assert 0.0 <= v <= 10.0
    for _ in range(1000):
        v = UniformJitter(0.3).apply(10.0, 0.0, rng)
        assert 7.0 <= v <= 10.0
    for _ in range(1000):
        v = DecorrelatedJitter(0.5, 10.0).apply(1.0, 0.5, rng)
        assert 0.5 <= v <= 10.0

    # 4. Circuit opens after threshold
    cb = CircuitBreaker(failure_threshold=2, recovery_timeout=60.0)
    for _ in range(2):
        try:
            cb.call(lambda: (_ for _ in ()).throw(ValueError("x")))
        except ValueError:
            pass
    try:
        cb.call(lambda: "nope")
        raise SystemExit("expected CircuitOpenError")
    except CircuitOpenError:
        pass

    print("jitterback smoke tests: OK", file=sys.stderr)
