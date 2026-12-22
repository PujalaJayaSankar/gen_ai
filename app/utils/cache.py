"""Valkey/Redis cache manager."""
import os
import json
from typing import Optional, Any, Union
import valkey

from app.config import settings


class CacheManager:
    """Valkey cache manager with async-like interface."""

    def __init__(self):
        self.client = None
        self._connect()

    def _connect(self):
        """Initialize Valkey connection."""
        try:
            self.client = valkey.Valkey(
                host=settings.VALKEY_HOST,
                port=settings.VALKEY_PORT,
                db=settings.VALKEY_DB,
                password=settings.VALKEY_PASSWORD,
                ssl=settings.VALKEY_SSL,
                decode_responses=True,
                socket_connect_timeout=5,
                socket_timeout=5
            )
            # Test connection
            self.client.ping()
            print("Valkey connection established")
        except Exception as e:
            print(f"Valkey connection error: {e}")
            self.client = None

    def is_connected(self) -> bool:
        """Check if cache is connected."""
        if not self.client:
            return False
        try:
            return self.client.ping()
        except Exception:
            return False

    def set(self, key: str, value: Union[str, int, float, dict, list], expire: int = 300) -> bool:
        """Set a key-value pair with optional expiry."""
        if not self.client:
            return False
        try:
            if isinstance(value, (dict, list)):
                value = json.dumps(value)
            elif not isinstance(value, str):
                value = str(value)
            return self.client.setex(key, expire, value)
        except Exception as e:
            print(f"Cache set error: {e}")
            return False

    def get(self, key: str) -> Optional[str]:
        """Get value by key."""
        if not self.client:
            return None
        try:
            return self.client.get(key)
        except Exception as e:
            print(f"Cache get error: {e}")
            return None

    def get_json(self, key: str) -> Optional[dict]:
        """Get and parse JSON value."""
        value = self.get(key)
        if value:
            try:
                return json.loads(value)
            except json.JSONDecodeError:
                return None
        return None

    def delete(self, key: str) -> bool:
        """Delete a key."""
        if not self.client:
            return False
        try:
            return self.client.delete(key) > 0
        except Exception as e:
            print(f"Cache delete error: {e}")
            return False

    def exists(self, key: str) -> bool:
        """Check if key exists."""
        if not self.client:
            return False
        try:
            return self.client.exists(key) > 0
        except Exception:
            return False

    def incr(self, key: str, amount: int = 1) -> Optional[int]:
        """Increment a numeric value."""
        if not self.client:
            return None
        try:
            return self.client.incrby(key, amount)
        except Exception as e:
            print(f"Cache incr error: {e}")
            return None

    def decr(self, key: str, amount: int = 1) -> Optional[int]:
        """Decrement a numeric value."""
        if not self.client:
            return None
        try:
            return self.client.decrby(key, amount)
        except Exception as e:
            print(f"Cache decr error: {e}")
            return None

    def set_hash(self, key: str, mapping: dict, expire: int = 300) -> bool:
        """Set hash fields."""
        if not self.client:
            return False
        try:
            pipe = self.client.pipeline()
            pipe.hset(key, mapping=mapping)
            if expire:
                pipe.expire(key, expire)
            pipe.execute()
            return True
        except Exception as e:
            print(f"Cache hset error: {e}")
            return False

    def get_hash(self, key: str) -> Optional[dict]:
        """Get all hash fields."""
        if not self.client:
            return None
        try:
            return self.client.hgetall(key)
        except Exception as e:
            print(f"Cache hgetall error: {e}")
            return None

    def get_hash_field(self, key: str, field: str) -> Optional[str]:
        """Get a single hash field."""
        if not self.client:
            return None
        try:
            return self.client.hget(key, field)
        except Exception:
            return None

    def add_to_set(self, key: str, *values: str, expire: int = 300) -> int:
        """Add values to a set."""
        if not self.client:
            return 0
        try:
            count = self.client.sadd(key, *values)
            if expire:
                self.client.expire(key, expire)
            return count
        except Exception as e:
            print(f"Cache sadd error: {e}")
            return 0

    def get_set(self, key: str) -> set:
        """Get all set members."""
        if not self.client:
            return set()
        try:
            return self.client.smembers(key)
        except Exception:
            return set()

    def remove_from_set(self, key: str, *values: str) -> int:
        """Remove values from a set."""
        if not self.client:
            return 0
        try:
            return self.client.srem(key, *values)
        except Exception as e:
            print(f"Cache srem error: {e}")
            return 0

    def add_to_sorted_set(self, key: str, mapping: dict, expire: int = 300) -> int:
        """Add members to a sorted set."""
        if not self.client:
            return 0
        try:
            count = self.client.zadd(key, mapping)
            if expire:
                self.client.expire(key, expire)
            return count
        except Exception as e:
            print(f"Cache zadd error: {e}")
            return 0

    def get_sorted_set_range(
        self,
        key: str,
        start: int = 0,
        end: int = -1,
        desc: bool = False,
        with_scores: bool = False
    ) -> list:
        """Get range from sorted set."""
        if not self.client:
            return []
        try:
            if desc:
                return self.client.zrevrange(key, start, end, withscores=with_scores)
            return self.client.zrange(key, start, end, withscores=with_scores)
        except Exception:
            return []


# Global cache instance
cache = CacheManager()