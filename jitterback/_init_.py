"""jitterback — retry policies with jitter and circuit-breaker primitives."""

from .backoff import Backoff, ConstantBackoff, ExponentialBackoff, LinearBackoff
from .jitter import (
    DecorrelatedJitter,
    FullJitter,
    NoJitter,
    UniformJitter,
)
from .policy import CircuitBreaker, CircuitOpenError, RetryPolicy, retry

__all__ = [
    "Backoff",
    "ConstantBackoff",
    "LinearBackoff",
    "ExponentialBackoff",
    "NoJitter",
    "FullJitter",
    "UniformJitter",
    "DecorrelatedJitter",
    "RetryPolicy",
    "CircuitBreaker",
    "CircuitOpenError",
    "retry",
]

__version__ = "0.4.2"
