import redis.asyncio as redis

from core.config import Settings


def redis_from_settings(settings: Settings) -> redis.Redis:
    return redis.from_url(settings.redis_url, decode_responses=True)
