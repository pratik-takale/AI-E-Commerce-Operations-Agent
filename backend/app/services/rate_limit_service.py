import logging

import redis
from fastapi import HTTPException

from app.redis_client import get_redis


logger = logging.getLogger(__name__)


RATE_LIMIT_SCRIPT = """
local count = redis.call('INCR', KEYS[1])
local ttl = redis.call('TTL', KEYS[1])

if ttl == -1 then
    redis.call('EXPIRE', KEYS[1], ARGV[1])
    ttl = tonumber(ARGV[1])
end

return {count, ttl}
"""


def enforce_rate_limit(
    scope: str,
    identifier: str,
    limit: int,
    window_seconds: int = 60,
) -> None:

    """Atomic fixed-window rate limiter."""

    if limit < 1 or window_seconds < 1:
        raise ValueError(
            "Rate limit and window must be positive"
        )

    key = f"ratelimit:{scope}:{identifier}"

    try:
        client = get_redis()

        count, ttl = client.eval(
            RATE_LIMIT_SCRIPT,
            1,
            key,
            window_seconds,
        )

    except redis.RedisError:
        logger.warning(
            "Redis unavailable, rate limiting failed"
        )

        raise HTTPException(
            status_code=503,
            detail={
                "code": "RATE_LIMIT_UNAVAILABLE",
                "message": "Service temporarily unavailable. "
                           "Please try again later.",
            },
            headers={
                "Retry-After": "5"
            },
        )

    if count > limit:
        raise HTTPException(
            status_code=429,
            detail={
                "code": "RATE_LIMITED",
                "message": "Too many requests. "
                           "Please try again later.",
            },
            headers={
                "Retry-After": str(max(ttl, 1))
            },
        )