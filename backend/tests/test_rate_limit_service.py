from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
import redis

from fastapi import HTTPException

from app.redis_client import get_redis
from app.services import rate_limit_service as limiter


@pytest.fixture
def scope():
    value = f"test-{uuid4().hex}"

    yield value

    get_redis().delete(
        f"ratelimit:{value}:user1",
        f"ratelimit:{value}:user2",
    )


def test_rate_limit_blocks_excess_requests(scope):
    limiter.enforce_rate_limit(scope, "user1", 2)
    limiter.enforce_rate_limit(scope, "user1", 2)

    with pytest.raises(HTTPException) as exc:
        limiter.enforce_rate_limit(scope, "user1", 2)

    assert exc.value.status_code == 429
    assert exc.value.detail["code"] == "RATE_LIMITED"
    assert int(exc.value.headers["Retry-After"]) > 0


def test_rate_limit_has_expiry(scope):
    limiter.enforce_rate_limit(
        scope, "user1", 5, window_seconds=60
    )

    key = f"ratelimit:{scope}:user1"

    assert 0 < get_redis().ttl(key) <= 60


def test_rate_limit_does_not_reset_window(scope):
    limiter.enforce_rate_limit(scope, "user1", 5)

    key = f"ratelimit:{scope}:user1"

    get_redis().expire(key, 10)

    limiter.enforce_rate_limit(scope, "user1", 5)

    assert 0 < get_redis().ttl(key) <= 10


def test_rate_limit_user_isolation(scope):
    limiter.enforce_rate_limit(scope, "user1", 1)

    # Different users have independent counters.
    limiter.enforce_rate_limit(scope, "user2", 1)

    with pytest.raises(HTTPException) as exc:
        limiter.enforce_rate_limit(scope, "user1", 1)

    assert exc.value.status_code == 429


def test_concurrent_rate_limiting(scope):

    def send_request():
        try:
            limiter.enforce_rate_limit(
                scope, "user1", 3
            )

            return 200

        except HTTPException as exc:
            return exc.status_code

    with ThreadPoolExecutor(max_workers=8) as executor:
        results = list(
            executor.map(
                lambda _: send_request(),
                range(8),
            )
        )

    assert results.count(200) == 3
    assert results.count(429) == 5


def test_redis_failure_blocks_request(monkeypatch):

    def unavailable():
        raise redis.RedisError("Redis unavailable")

    monkeypatch.setattr(
        limiter,
        "get_redis",
        unavailable,
    )

    with pytest.raises(HTTPException) as exc:
        limiter.enforce_rate_limit(
            "login", "test-user", 5
        )

    assert exc.value.status_code == 503

    assert (
        exc.value.detail["code"]
        == "RATE_LIMIT_UNAVAILABLE"
    )