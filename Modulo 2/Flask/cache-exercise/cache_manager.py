
import json
import logging

import redis
from redis.exceptions import RedisError

from config import REDIS_HOST, REDIS_PASSWORD, REDIS_PORT

logger = logging.getLogger(__name__)


class CacheManager:
    """Small wrapper around Redis.

    If Redis is down, every method fails silently (it only logs a
    warning) so the API keeps working by reading from the database.
    """

    def __init__(self, host, port, password=None):
        self.redis_client = redis.Redis(
            host=host,
            port=port,
            password=password,
            decode_responses=True,
            socket_connect_timeout=2,
            socket_timeout=2,
        )

    def store_data(self, key, value, time_to_live=None):
        try:
            self.redis_client.set(key, json.dumps(value), ex=time_to_live)
            return True
        except RedisError as error:
            logger.warning("Could not store cache key '%s': %s", key, error)
            return False

    def get_data(self, key):
        try:
            cached_value = self.redis_client.get(key)
        except RedisError as error:
            logger.warning("Could not read cache key '%s': %s", key, error)
            return None

        if cached_value is None:
            logger.info("Cache MISS: %s", key)
            return None

        try:
            data = json.loads(cached_value)
        except ValueError:
            # Corrupted value: remove it and go to the database.
            self.delete_data(key)
            return None

        logger.info("Cache HIT: %s", key)
        return data

    def delete_data(self, *keys):
        if not keys:
            return True

        try:
            self.redis_client.delete(*keys)
            logger.info("Cache INVALIDATED: %s", ", ".join(keys))
            return True
        except RedisError as error:
            logger.warning("Could not delete cache keys %s: %s", keys, error)
            return False


cache_manager = CacheManager(
    host=REDIS_HOST,
    port=REDIS_PORT,
    password=REDIS_PASSWORD,
)
