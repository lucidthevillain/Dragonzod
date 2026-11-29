# jitterback

Retry policies with jitter and circuit-breaker primitives. Zero dependencies. Python 3.9+.
One file: `jitterback.py`.

## Why

Most retry libraries give you exponential backoff and stop there. Jitter is where
correlated retries die — a hundred clients backing off on the same schedule still
hit the server in lockstep. `jitterback` makes jitter a first-class object you
compose with any backoff schedule, and ships a circuit breaker on the same clock.

- `Backoff`: constant, linear, exponential (with cap).
- `Jitter`: no-jitter, full, uniform, decorrelated (AWS reference).
- Sync + async (`RetryPolicy.call_async`).
- `CircuitBreaker` with failure threshold and half-open probe.
- Jitter strategies follow AWS Architecture Blog, "Exponential Backoff and Jitter"
  (Marc Brooker, 2015).

## Use

Copy `jitterback.py` into your project, or vendor it. No package install needed.

```python
from jitterback import ExponentialBackoff, FullJitter, RetryPolicy

policy = RetryPolicy(
    max_attempts=5,
    backoff=ExponentialBackoff(base=0.25, factor=2.0, cap=10.0),
    jitter=FullJitter(),
    retry_on=(ConnectionError, TimeoutError),
)
result = policy.call(lambda: fetch_remote())
