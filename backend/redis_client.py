"""Redis connection pool configuration and lifecycle helpers."""

import os

import redis

# Read the Redis connection URL from environment variables.
# Docker Compose uses redis as the hostname.
REDIS_URL = os.getenv(
    "REDIS_URL",
    "redis://127.0.0.1:6379/0",
)

# Create one reusable Redis connection pool.
redis_client = redis.Redis.from_url(
    REDIS_URL,
    decode_responses=True,
    socket_connect_timeout=3,
    socket_timeout=3,
    health_check_interval=30,
)


def check_redis_connection():
    """Check whether Redis is reachable."""
    return redis_client.ping()


def close_redis_connection():
    """Close the Redis connection pool."""
    redis_client.close()
