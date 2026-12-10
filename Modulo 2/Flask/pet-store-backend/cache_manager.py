import json
import logging

import redis
from flask import current_app
from redis.exceptions import RedisError

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Cache keys and TTLs (see docs/DOCUMENTATION.md for the reasons)
# ---------------------------------------------------------------------------

PRODUCT_LIST_KEY = "products:all"
CATEGORY_LIST_KEY = "categories:all"
ALL_INVOICES_KEY = "invoices:all"

PRODUCT_TTL = 60 * 10  # 10 minutes
CATEGORY_TTL = 60 * 60  # 1 hour
INVOICE_TTL = 60 * 30  # 30 minutes


def product_key(product_id):
    return f"product:{product_id}"


def category_key(category_id):
    return f"category:{category_id}"


def invoice_key(invoice_number):
    return f"invoice:{invoice_number}"


def user_invoices_key(user_id):
    return f"invoices:user:{user_id}"


# ---------------------------------------------------------------------------
# Redis wrapper
# ---------------------------------------------------------------------------


class CacheManager:
    """Small wrapper around Redis.

    If Redis is down, every method fails silently (it only logs a
    warning) so the API keeps working by reading from the database.
    """

    def __init__(self, redis_client):
        self.redis_client = redis_client

    @classmethod
    def from_config(cls, host, port, password=None):
        client = redis.Redis(
            host=host,
            port=port,
            password=password,
            decode_responses=True,
            socket_connect_timeout=2,
            socket_timeout=2,
        )
        return cls(client)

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
        keys = [key for key in keys if key]

        if not keys:
            return True

        try:
            self.redis_client.delete(*keys)
            logger.info("Cache INVALIDATED: %s", ", ".join(keys))
            return True
        except RedisError as error:
            logger.warning("Could not delete cache keys %s: %s", keys, error)
            return False


def get_cache():
    return current_app.extensions["cache"]
