from backend.app.services.rate_limit import SlidingWindowRateLimiter


def test_limits_per_key() -> None:
    limiter = SlidingWindowRateLimiter(limit=2, window_seconds=60)
    assert limiter.hit("a") is None
    assert limiter.hit("a") is None
    retry_after = limiter.hit("a")
    assert retry_after is not None
    assert 0 < retry_after <= 60
    assert limiter.hit("b") is None


def test_window_expires() -> None:
    limiter = SlidingWindowRateLimiter(limit=1, window_seconds=0.01)
    assert limiter.hit("a") is None
    import time

    time.sleep(0.02)
    assert limiter.hit("a") is None
