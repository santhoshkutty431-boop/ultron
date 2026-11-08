"""
CREATOR OS — Creator Bridge Atomic Distributed Rate Limiter
Supports:
  1. Redis Atomic Sliding-Window Token Bucket (for multi-worker production containers)
  2. Thread-Safe In-Memory Sliding-Window Fallback (for offline/standalone testing)
"""

import time
from threading import Lock
from typing import Dict, List, Optional, Tuple
from backend.app.core.config import settings
from backend.app.core.logging import get_logger

logger = get_logger("creator_os.bridge.rate_limiter")


class BridgeRateLimiter:
    """
    Pluggable sliding-window rate limiter supporting Redis and thread-safe memory backends.
    """

    def __init__(self, redis_url: Optional[str] = None):
        self.redis_url = redis_url or settings.REDIS_URL
        self._redis_client = None
        self._memory_lock = Lock()
        self._memory_buckets: Dict[str, List[float]] = {}
        self._init_backend()

    def _init_backend(self):
        try:
            import redis
            client = redis.from_url(self.redis_url, socket_timeout=1.0, socket_connect_timeout=1.0)
            client.ping()
            self._redis_client = client
            logger.info(f"BridgeRateLimiter connected to atomic Redis backend at {self.redis_url}")
        except Exception as e:
            logger.warning(
                f"Redis unavailable for BridgeRateLimiter ({e}). "
                "Using thread-safe atomic memory fallback backend."
            )
            self._redis_client = None

    @property
    def is_redis_active(self) -> bool:
        return self._redis_client is not None

    def check_rate_limit(
        self,
        key: str,
        max_requests: int = 60,
        window_seconds: int = 60,
    ) -> Tuple[bool, int]:
        """
        Validates request rate against sliding window.
        Returns:
            (allowed: bool, retry_after_seconds: int)
        """
        now = time.time()
        window_start = now - window_seconds

        # 1. Redis Backend (Production Atomic Multi-Worker)
        if self._redis_client:
            redis_key = f"bridge_rl:{key}"
            try:
                pipe = self._redis_client.pipeline()
                # Remove timestamps older than window
                pipe.zremrangebyscore(redis_key, 0, window_start)
                # Count remaining timestamps in window
                pipe.zcard(redis_key)
                # Add current timestamp
                pipe.zadd(redis_key, {str(now): now})
                # Set TTL to clean up idle keys
                pipe.expire(redis_key, window_seconds + 5)
                results = pipe.execute()

                current_count = results[1]
                if current_count >= max_requests:
                    # Remove the tentatively added item since request is denied
                    self._redis_client.zrem(redis_key, str(now))
                    # Oldest record in window
                    oldest = self._redis_client.zrange(redis_key, 0, 0, withscores=True)
                    retry_after = int(window_seconds - (now - oldest[0][1])) if oldest else 1
                    return False, max(1, retry_after)

                return True, 0
            except Exception as e:
                logger.warning(f"Redis rate limit check failed ({e}); falling back to in-memory check.")
                # Fall through to memory fallback on temporary Redis communication fault

        # 2. Thread-Safe In-Memory Fallback
        with self._memory_lock:
            timestamps = self._memory_buckets.get(key, [])
            # Prune old timestamps
            timestamps = [t for t in timestamps if t > window_start]

            if len(timestamps) >= max_requests:
                oldest = timestamps[0]
                retry_after = int(window_seconds - (now - oldest))
                self._memory_buckets[key] = timestamps
                return False, max(1, retry_after)

            timestamps.append(now)
            self._memory_buckets[key] = timestamps
            return True, 0

    def reset(self, key: Optional[str] = None):
        """Resets rate limit counter for a key or all keys (useful for testing)."""
        if self._redis_client:
            try:
                if key:
                    self._redis_client.delete(f"bridge_rl:{key}")
                else:
                    keys = self._redis_client.keys("bridge_rl:*")
                    if keys:
                        self._redis_client.delete(*keys)
            except Exception:
                pass

        with self._memory_lock:
            if key:
                self._memory_buckets.pop(key, None)
            else:
                self._memory_buckets.clear()


# Global Singleton Rate Limiter
bridge_rate_limiter = BridgeRateLimiter()
