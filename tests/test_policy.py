import pytest

from jitterback.backoff import ConstantBackoff
from jitterback.jitter import NoJitter
from jitterback.policy import CircuitBreaker, CircuitOpenError, RetryPolicy


def test_retry_eventually_succeeds():
    calls = {"n": 0}

    def flaky():
        calls["n"] += 1
        if calls["n"] < 3:
            raise ValueError("boom")
        return "ok"

    policy = RetryPolicy(
        max_attempts=5,
        backoff=ConstantBackoff(0.0),
        jitter=NoJitter(),
    )
    assert policy.call(flaky) == "ok"
    assert calls["n"] == 3


def test_retry_exhausts():
    policy = RetryPolicy(
        max_attempts=3,
        backoff=ConstantBackoff(0.0),
        jitter=NoJitter(),
    )
    with pytest.raises(ValueError):
        policy.call(lambda: (_ for _ in ()).throw(ValueError("nope")))


def test_circuit_opens():
    cb = CircuitBreaker(failure_threshold=2, recovery_timeout=60.0)
    for _ in range(2):
        with pytest.raises(ValueError):
            cb.call(lambda: (_ for _ in ()).throw(ValueError("x")))
    with pytest.raises(CircuitOpenError):
        cb.call(lambda: "should not run")
