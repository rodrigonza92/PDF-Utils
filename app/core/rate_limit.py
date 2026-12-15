"""Rate limiting implementation for PDF Utils API.

This module provides rate limiting functionality to prevent abuse and ensure
fair usage of the API. Supports multiple storage backends (memory, Redis).
"""

import time
import logging
from typing import Dict, Optional, Tuple
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta
import hashlib
import ipaddress

from app.config.settings import settings

logger = logging.getLogger(__name__)


@dataclass
class RateLimitInfo:
    """Information about rate limit status."""
    allowed: bool
    remaining: int
    reset_time: datetime
    limit: int
    period: int
    retry_after: Optional[int] = None


class RateLimitStorage:
    """Base class for rate limit storage backends."""
    
    def get(self, key: str) -> Optional[Dict]:
        """Get rate limit data for a key."""
        raise NotImplementedError
    
    def set(self, key: str, data: Dict, ttl: int) -> None:
        """Set rate limit data for a key with TTL."""
        raise NotImplementedError
    
    def delete(self, key: str) -> None:
        """Delete rate limit data for a key."""
        raise NotImplementedError
    
    def clear_all(self) -> None:
        """Clear all rate limit data."""
        raise NotImplementedError


class MemoryRateLimitStorage(RateLimitStorage):
    """In-memory rate limit storage using defaultdict."""
    
    def __init__(self):
        self._storage: Dict[str, Tuple[Dict, float]] = {}
        self._lock = False  # Simple lock for thread safety
    
    def get(self, key: str) -> Optional[Dict]:
        """Get rate limit data for a key."""
        if key in self._storage:
            data, expiry = self._storage[key]
            if time.time() < expiry:
                return data
            else:
                # Expired, remove it
                del self._storage[key]
        return None
    
    def set(self, key: str, data: Dict, ttl: int) -> None:
        """Set rate limit data for a key with TTL."""
        expiry = time.time() + ttl
        self._storage[key] = (data, expiry)
    
    def delete(self, key: str) -> None:
        """Delete rate limit data for a key."""
        if key in self._storage:
            del self._storage[key]
    
    def clear_all(self) -> None:
        """Clear all rate limit data."""
        self._storage.clear()
    
    def cleanup_expired(self) -> int:
        """Remove expired entries and return count of removed entries."""
        current_time = time.time()
        expired_keys = [
            key for key, (_, expiry) in self._storage.items()
            if current_time >= expiry
        ]
        for key in expired_keys:
            del self._storage[key]
        return len(expired_keys)
    
    def get_stats(self) -> Dict:
        """Get storage statistics."""
        current_time = time.time()
        active_entries = sum(
            1 for _, expiry in self._storage.values()
            if current_time < expiry
        )
        return {
            "total_entries": len(self._storage),
            "active_entries": active_entries,
            "expired_entries": len(self._storage) - active_entries
        }


class RedisRateLimitStorage(RateLimitStorage):
    """Redis-based rate limit storage.
    
    This is a placeholder for Redis implementation.
    To use Redis, install: pip install redis
    """
    
    def __init__(self, redis_url: str = None):
        self.redis_url = redis_url or settings.rate_limit_redis_url
        self._client = None
        self._try_connect()
    
    def _try_connect(self):
        """Try to connect to Redis."""
        try:
            import redis
            self._client = redis.from_url(self.redis_url, decode_responses=True)
            # Test connection
            self._client.ping()
            logger.info(f"Connected to Redis at {self.redis_url}")
        except ImportError:
            logger.warning("Redis package not installed. Falling back to memory storage.")
            self._client = None
        except Exception as e:
            logger.warning(f"Failed to connect to Redis: {e}. Falling back to memory storage.")
            self._client = None
    
    def get(self, key: str) -> Optional[Dict]:
        """Get rate limit data for a key."""
        if not self._client:
            return None
        
        try:
            data = self._client.get(key)
            if data:
                import json
                return json.loads(data)
        except Exception as e:
            logger.error(f"Error getting from Redis: {e}")
        return None
    
    def set(self, key: str, data: Dict, ttl: int) -> None:
        """Set rate limit data for a key with TTL."""
        if not self._client:
            return
        
        try:
            import json
            self._client.setex(key, ttl, json.dumps(data))
        except Exception as e:
            logger.error(f"Error setting to Redis: {e}")
    
    def delete(self, key: str) -> None:
        """Delete rate limit data for a key."""
        if not self._client:
            return
        
        try:
            self._client.delete(key)
        except Exception as e:
            logger.error(f"Error deleting from Redis: {e}")
    
    def clear_all(self) -> None:
        """Clear all rate limit data (use with caution!)."""
        if not self._client:
            return
        
        try:
            # Only clear keys with our prefix
            keys = self._client.keys("ratelimit:*")
            if keys:
                self._client.delete(*keys)
        except Exception as e:
            logger.error(f"Error clearing Redis: {e}")
    
    def get_stats(self) -> Dict:
        """Get storage statistics."""
        if not self._client:
            return {"error": "Redis not connected"}
        
        try:
            keys = self._client.keys("ratelimit:*")
            return {
                "total_entries": len(keys),
                "storage_type": "redis",
                "redis_url": self.redis_url
            }
        except Exception as e:
            logger.error(f"Error getting Redis stats: {e}")
            return {"error": str(e)}


class RateLimiter:
    """Rate limiter using sliding window algorithm."""
    
    def __init__(
        self,
        requests: int = None,
        period: int = None,
        burst: int = None,
        storage: RateLimitStorage = None
    ):
        """Initialize rate limiter.
        
        Args:
            requests: Number of requests allowed per period
            period: Time period in seconds
            burst: Number of burst requests allowed
            storage: Storage backend for rate limit data
        """
        self.requests = requests or settings.rate_limit_requests
        self.period = period or settings.rate_limit_period
        self.burst = burst or settings.rate_limit_burst
        
        # Initialize storage
        if storage is None:
            if settings.rate_limit_storage_type == "redis":
                self.storage = RedisRateLimitStorage()
                # Fallback to memory if Redis is not available
                if not isinstance(self.storage, RedisRateLimitStorage) or self.storage._client is None:
                    logger.info("Using in-memory storage for rate limiting")
                    self.storage = MemoryRateLimitStorage()
            else:
                self.storage = MemoryRateLimitStorage()
                logger.info("Using in-memory storage for rate limiting")
        else:
            self.storage = storage
        
        logger.info(
            f"Rate limiter initialized: {self.requests} requests/{self.period}s, "
            f"burst: {self.burst}, storage: {type(self.storage).__name__}"
        )
    
    def _get_client_key(self, client_ip: str, endpoint: str = None) -> str:
        """Generate a unique key for the client.
        
        Args:
            client_ip: Client IP address
            endpoint: Optional endpoint path for per-endpoint limiting
            
        Returns:
            Unique key for the client
        """
        # Sanitize IP address
        try:
            ip = ipaddress.ip_address(client_ip)
            # For IPv4, use the full address
            # For IPv6, you might want to use a subnet
            if ip.version == 6:
                # Use /64 subnet for IPv6
                network = ipaddress.ip_network(f"{client_ip}/64", strict=False)
                client_ip = str(network.network_address)
        except ValueError:
            # Invalid IP, use as-is
            pass
        
        # Create hash of IP and optional endpoint
        key_parts = [client_ip]
        if endpoint:
            key_parts.append(endpoint)
        
        key_string = ":".join(key_parts)
        key_hash = hashlib.md5(key_string.encode()).hexdigest()
        
        return f"ratelimit:{key_hash}"
    
    def check_rate_limit(
        self,
        client_ip: str,
        endpoint: str = None
    ) -> RateLimitInfo:
        """Check if a request is allowed under rate limits.
        
        Args:
            client_ip: Client IP address
            endpoint: Optional endpoint path
            
        Returns:
            RateLimitInfo with status and details
        """
        key = self._get_client_key(client_ip, endpoint)
        current_time = time.time()
        
        # Get existing data
        data = self.storage.get(key)
        
        if data is None:
            # First request
            data = {
                "count": 1,
                "first_request": current_time,
                "burst_count": 1,
                "burst_first": current_time
            }
            self.storage.set(key, data, self.period)
            
            reset_time = datetime.fromtimestamp(current_time + self.period)
            return RateLimitInfo(
                allowed=True,
                remaining=self.requests - 1,
                reset_time=reset_time,
                limit=self.requests,
                period=self.period
            )
        
        # Check if period has expired
        time_since_first = current_time - data["first_request"]
        if time_since_first >= self.period:
            # Reset counters
            data["count"] = 1
            data["first_request"] = current_time
            data["burst_count"] = 1
            data["burst_first"] = current_time
            self.storage.set(key, data, self.period)
            
            reset_time = datetime.fromtimestamp(current_time + self.period)
            return RateLimitInfo(
                allowed=True,
                remaining=self.requests - 1,
                reset_time=reset_time,
                limit=self.requests,
                period=self.period
            )
        
        # Check burst limit
        time_since_burst = current_time - data["burst_first"]
        if time_since_burst < 1.0:  # Burst window is 1 second
            if data["burst_count"] >= self.burst:
                # Burst limit exceeded
                retry_after = int(1.0 - time_since_burst) + 1
                reset_time = datetime.fromtimestamp(data["first_request"] + self.period)
                return RateLimitInfo(
                    allowed=False,
                    remaining=0,
                    reset_time=reset_time,
                    limit=self.requests,
                    period=self.period,
                    retry_after=retry_after
                )
            data["burst_count"] += 1
        else:
            # Reset burst counter
            data["burst_count"] = 1
            data["burst_first"] = current_time
        
        # Check main rate limit
        if data["count"] >= self.requests:
            # Rate limit exceeded
            retry_after = int(data["first_request"] + self.period - current_time) + 1
            reset_time = datetime.fromtimestamp(data["first_request"] + self.period)
            return RateLimitInfo(
                allowed=False,
                remaining=0,
                reset_time=reset_time,
                limit=self.requests,
                period=self.period,
                retry_after=retry_after
            )
        
        # Increment counter
        data["count"] += 1
        self.storage.set(key, data, int(self.period - time_since_first))
        
        reset_time = datetime.fromtimestamp(data["first_request"] + self.period)
        return RateLimitInfo(
            allowed=True,
            remaining=self.requests - data["count"],
            reset_time=reset_time,
            limit=self.requests,
            period=self.period
        )
    
    def get_stats(self) -> Dict:
        """Get rate limiter statistics."""
        stats = self.storage.get_stats()
        stats.update({
            "requests_per_period": self.requests,
            "period_seconds": self.period,
            "burst_limit": self.burst
        })
        return stats
    
    def clear_client(self, client_ip: str, endpoint: str = None) -> None:
        """Clear rate limit data for a specific client.
        
        Args:
            client_ip: Client IP address
            endpoint: Optional endpoint path
        """
        key = self._get_client_key(client_ip, endpoint)
        self.storage.delete(key)
    
    def clear_all(self) -> None:
        """Clear all rate limit data."""
        self.storage.clear_all()


# Global rate limiter instance
_global_rate_limiter = None


def get_rate_limiter() -> RateLimiter:
    """Get or create the global rate limiter instance.
    
    Returns:
        RateLimiter instance
    """
    global _global_rate_limiter
    
    if _global_rate_limiter is None:
        _global_rate_limiter = RateLimiter()
    
    return _global_rate_limiter


def reset_rate_limiter():
    """Reset the global rate limiter instance."""
    global _global_rate_limiter
    _global_rate_limiter = None
