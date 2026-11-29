"""Backoff schedules — deterministic delay growth without jitter."""

from __future__ import annotations

import math
import random
from abc import ABC, abstractmethod


class Backoff(ABC):
    """Base class for backoff schedules."""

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
    def __init__(
        self,
        base: float = 0.5,
        factor: float = 2.0,
        cap: float | None = 30.0,
    ) -> None:
        self.base = base
        self.factor = factor
        self.cap = cap

    def delay(self, attempt: int, rng: random.Random | None = None) -> float:
        d = self.base * math.pow(self.factor, attempt)
        return min(d, self.cap) if self.cap is not None else d
