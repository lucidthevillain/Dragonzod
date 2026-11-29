"""Jitter strategies — applied on top of a Backoff delay to desynchronize callers."""

from __future__ import annotations

import random
from abc import ABC, abstractmethod


class Jitter(ABC):
    @abstractmethod
    def apply(
        self, delay: float, previous: float, rng: random.Random
    ) -> float:
        ...


class NoJitter(Jitter):
    def apply(self, delay: float, previous: float, rng: random.Random) -> float:
        return delay


class FullJitter(Jitter):
    """Uniform random in [0, delay]. Recommended by AWS Architecture Blog."""

    def apply(self, delay: float, previous: float, rng: random.Random) -> float:
        return rng.uniform(0.0, delay)


class UniformJitter(Jitter):
    """Uniform random in [delay * (1 - ratio), delay]."""

    def __init__(self, ratio: float = 0.5) -> None:
        if not 0.0 <= ratio <= 1.0:
            raise ValueError("ratio must be in [0, 1]")
        self.ratio = ratio

    def apply(self, delay: float, previous: float, rng: random.Random) -> float:
        low = delay * (1.0 - self.ratio)
        return rng.uniform(low, delay)


class DecorrelatedJitter(Jitter):
    """delay = uniform(base, previous * 3) — AWS 'decorrelated jitter'."""

    def __init__(self, base: float = 0.5, cap: float = 30.0) -> None:
        self.base = base
        self.cap = cap

    def apply(self, delay: float, previous: float, rng: random.Random) -> float:
        upper = max(self.base, previous * 3.0)
        return min(rng.uniform(self.base, upper), self.cap)
