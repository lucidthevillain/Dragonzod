import random

from jitterback.jitter import DecorrelatedJitter, FullJitter, NoJitter, UniformJitter


def test_no_jitter():
    assert NoJitter().apply(5.0, 0.0, random.Random(1)) == 5.0


def test_full_jitter_bounds():
    rng = random.Random(42)
    j = FullJitter()
    for _ in range(1000):
        v = j.apply(10.0, 0.0, rng)
        assert 0.0 <= v <= 10.0


def test_uniform_jitter_bounds():
    rng = random.Random(42)
    j = UniformJitter(ratio=0.3)
    for _ in range(1000):
        v = j.apply(10.0, 0.0, rng)
        assert 7.0 <= v <= 10.0


def test_decorrelated_bounds():
    rng = random.Random(42)
    j = DecorrelatedJitter(base=0.5, cap=10.0)
    v = j.apply(1.0, 0.5, rng)
    assert 0.5 <= v <= 10.0
