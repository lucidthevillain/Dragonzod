import random

from jitterback.backoff import ConstantBackoff, ExponentialBackoff, LinearBackoff


def test_constant():
    b = ConstantBackoff(2.0)
    assert b.delay(0) == 2.0
    assert b.delay(10) == 2.0


def test_linear():
    b = LinearBackoff(step=0.5)
    assert b.delay(0) == 0.5
    assert b.delay(3) == 2.0


def test_exponential_cap():
    b = ExponentialBackoff(base=1.0, factor=2.0, cap=5.0)
    assert b.delay(0) == 1.0
    assert b.delay(3) == 5.0
