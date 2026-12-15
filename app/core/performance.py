"""Performance optimization utilities for PDF processing.

This module provides utilities for batch processing, memory management,
caching, and timeout handling for large PDF files.
"""

from pathlib import Path
from typing import Dict, Any, Optional, Callable, List
import logging
import gc
from functools import lru_cache, wraps
from hashlib import md5
import time
from contextlib import contextmanager
from datetime import datetime
import psutil
import threading

from app.config.settings import settings

logger = logging.getLogger(__name__)


@contextmanager
def memory_cleanup():
    """Context manager for memory cleanup.
    
    Forces garbage collection and frees memory after operations.
    
    Example:
        >>> with memory_cleanup():
        ...     # Perform memory-intensive operation
        ...     pass
        # Memory is automatically cleaned up
    """
    try:
        yield
    finally:
        # Force garbage collection
        gc.collect()
        logger.debug("Memory cleanup performed")


def process_in_batches(
    total_items: int,
    batch_size: int,
    process_func: Callable[[int, int], Any],
    *args: Any,
    **kwargs: Any
) -> list:
    """Process items in batches to optimize memory usage.
    
    Args:
        total_items: Total number of items to process
        batch_size: Number of items to process per batch
        process_func: Function to call for each batch
        *args: Additional arguments to pass to process_func
        **kwargs: Additional keyword arguments to pass to process_func
        
    Returns:
        List of results from all batches
        
    Example:
        >>> def process_batch(start, end, *args, **kwargs):
        ...     # Process items from start to end
        ...     pass
        >>> 
        >>> results = process_in_batches(100, 10, process_batch)
        # Processes 100 items in batches of 10
    """
    results = []
    num_batches = (total_items + batch_size - 1) // batch_size
    
    logger.info(f"Processing {total_items} items in {num_batches} batches of {batch_size} items each")
    
    for batch_num in range(num_batches):
        start_idx = batch_num * batch_size
        end_idx = min(start_idx + batch_size, total_items)
        
        logger.debug(f"Processing batch {batch_num + 1}/{num_batches}: items {start_idx} to {end_idx}")
        
        try:
            with memory_cleanup():
                batch_result = process_func(start_idx, end_idx, *args, **kwargs)
                if batch_result is not None:
                    results.extend(batch_result)
        except Exception as e:
            logger.error(f"Error processing batch {batch_num + 1}: {e}")
            raise
    
    logger.info(f"Completed processing {len(results)} items in {num_batches} batches")
    return results


@lru_cache(maxsize=settings.cache_max_size)
def cached_operation(operation: str, file_hash: str, *args: Any, **kwargs: Any) -> Any:
    """Cache operation results based on file hash.
    
    Args:
        operation: Name of the operation being cached
        file_hash: Hash of the input file
        *args: Additional arguments for the operation
        **kwargs: Additional keyword arguments for the operation
        
    Returns:
        Cached result if available, None otherwise
        
    Example:
        >>> result = cached_operation("pdf_to_word", file_hash, pdf_path, output_path)
        # Returns cached result if available
    """
    cache_key = f"{operation}:{file_hash}"
    return None  # This is a placeholder - actual caching would be implemented here


def get_file_hash(file_path: Path) -> str:
    """Calculate MD5 hash of a file for caching purposes.
    
    Args:
        file_path: Path to the file
        
    Returns:
        MD5 hash of the file as a hex string
    """
    with open(file_path, 'rb') as f:
        file_hash = md5(f.read()).hexdigest()
    return file_hash


class TimeoutException(Exception):
    """Exception raised when operation times out."""
    pass


def with_timeout(timeout_seconds: int):
    """Context manager for timeout handling.
    
    Args:
        timeout_seconds: Timeout in seconds
        
    Example:
        >>> try:
        ...     with with_timeout(60):
        ...         # Perform operation
        ...         pass
        ... except TimeoutException:
        ...         # Handle timeout
        ...         pass
    """
    @contextmanager
    def timeout_context():
        start_time = time.time()
        
        try:
            yield
        finally:
            elapsed_time = time.time() - start_time
            if elapsed_time > timeout_seconds:
                raise TimeoutException(f"Operation timed out after {elapsed_time:.2f} seconds (limit: {timeout_seconds}s)")
    
    return timeout_context()


def validate_memory_usage(current_memory_mb: float, limit_mb: int = settings.memory_limit_mb) -> None:
    """Validate that current memory usage is within limits.
    
    Args:
        current_memory_mb: Current memory usage in MB
        limit_mb: Memory limit in MB (default from settings)
        
    Raises:
        TimeoutException: If memory limit is exceeded
    """
    if current_memory_mb > limit_mb:
        raise TimeoutException(
            f"Memory limit exceeded: {current_memory_mb:.2f}MB > {limit_mb}MB"
        )
    
    logger.debug(f"Memory usage: {current_memory_mb:.2f}MB / {limit_mb}MB")


def estimate_processing_time(
    num_pages: int,
    estimated_time_per_page: float = 0.5
) -> float:
    """Estimate total processing time based on number of pages.
    
    Args:
        num_pages: Number of pages to process
        estimated_time_per_page: Estimated time per page in seconds
        
    Returns:
        Estimated total processing time in seconds
    """
    total_time = num_pages * estimated_time_per_page
    logger.info(f"Estimated processing time for {num_pages} pages: {total_time:.2f} seconds")
    return total_time


def should_use_batch_processing(num_pages: int, batch_size: int = settings.batch_size) -> bool:
    """Determine if batch processing should be used.
    
    Args:
        num_pages: Number of pages to process
        batch_size: Batch size threshold
        
    Returns:
        True if batch processing should be used, False otherwise
    """
    return num_pages > batch_size


def get_optimal_batch_size(
    num_pages: int,
    max_batch_size: int = settings.batch_size,
    min_batch_size: int = 10
) -> int:
    """Calculate optimal batch size based on number of pages.
    
    Args:
        num_pages: Total number of pages
        max_batch_size: Maximum allowed batch size
        min_batch_size: Minimum allowed batch size
        
    Returns:
        Optimal batch size
    """
    # Use smaller batches for very large files
    if num_pages > 500:
        return min_batch_size
    elif num_pages > 200:
        return max_batch_size // 2
    else:
        return max_batch_size


class PerformanceMonitor:
    """Monitor and log performance metrics."""
    
    def __init__(self, operation_name: str):
        self.operation_name = operation_name
        self.start_time = None
        self.end_time = None
        self.memory_before = None
        self.memory_after = None
    
    def start(self):
        """Start monitoring."""
        import psutil
        process = psutil.Process()
        self.memory_before = process.memory_info().rss / 1024 / 1024  # Convert to MB
        self.start_time = time.time()
        logger.debug(f"Started monitoring: {self.operation_name}")
    
    def stop(self):
        """Stop monitoring and log metrics."""
        import psutil
        process = psutil.Process()
        self.memory_after = process.memory_info().rss / 1024 / 1024  # Convert to MB
        self.end_time = time.time()
        
        elapsed_time = self.end_time - self.start_time
        memory_used = self.memory_after - self.memory_before
        
        logger.info(
            f"Completed {self.operation_name}: "
            f"time={elapsed_time:.2f}s, "
            f"memory_delta={memory_used:.2f}MB"
        )
        
        return {
            "operation": self.operation_name,
            "elapsed_time": elapsed_time,
            "memory_used_mb": memory_used,
            "memory_before_mb": self.memory_before,
            "memory_after_mb": self.memory_after
        }


def get_memory_usage() -> float:
    """Get current memory usage in MB.
    
    Returns:
        Current memory usage in MB
    """
    process = psutil.Process()
    return process.memory_info().rss / 1024 / 1024


def get_system_memory_info() -> Dict[str, Any]:
    """Get system memory information.
    
    Returns:
        Dictionary with memory information
    """
    memory = psutil.virtual_memory()
    return {
        "total_mb": memory.total / (1024 ** 2),
        "available_mb": memory.available / (1024 ** 2),
        "used_mb": memory.used / (1024 ** 2),
        "percent": memory.percent,
        "free_mb": memory.free / (1024 ** 2)
    }


def get_cpu_usage() -> float:
    """Get current CPU usage percentage.
    
    Returns:
        CPU usage percentage
    """
    return psutil.cpu_percent(interval=0.1)


def get_disk_usage(path: Path = None) -> Dict[str, Any]:
    """Get disk usage information.
    
    Args:
        path: Path to check disk usage for (defaults to temp directory)
        
    Returns:
        Dictionary with disk usage information
    """
    if path is None:
        path = settings.temp_dir
    
    disk = psutil.disk_usage(str(path))
    return {
        "total_gb": disk.total / (1024 ** 3),
        "used_gb": disk.used / (1024 ** 3),
        "free_gb": disk.free / (1024 ** 3),
        "percent": disk.percent
    }


class OperationCache:
    """LRU cache for operation results with TTL support."""
    
    def __init__(self, max_size: int = 100, ttl: int = 3600):
        """Initialize operation cache.
        
        Args:
            max_size: Maximum number of items in cache
            ttl: Time to live in seconds
        """
        self.max_size = max_size
        self.ttl = ttl
        self._cache: Dict[str, tuple] = {}
        self._lock = threading.Lock()
    
    def get(self, key: str) -> Optional[Any]:
        """Get value from cache.
        
        Args:
            key: Cache key
            
        Returns:
            Cached value or None if not found or expired
        """
        with self._lock:
            if key in self._cache:
                value, timestamp = self._cache[key]
                if time.time() - timestamp < self.ttl:
                    logger.debug(f"Cache hit for key: {key}")
                    return value
                else:
                    # Expired, remove it
                    del self._cache[key]
                    logger.debug(f"Cache expired for key: {key}")
            return None
    
    def set(self, key: str, value: Any) -> None:
        """Set value in cache.
        
        Args:
            key: Cache key
            value: Value to cache
        """
        with self._lock:
            # Remove oldest item if cache is full
            if len(self._cache) >= self.max_size and key not in self._cache:
                oldest_key = min(self._cache.keys(), key=lambda k: self._cache[k][1])
                del self._cache[oldest_key]
                logger.debug(f"Cache evicted oldest key: {oldest_key}")
            
            self._cache[key] = (value, time.time())
            logger.debug(f"Cache set for key: {key}")
    
    def delete(self, key: str) -> None:
        """Delete value from cache.
        
        Args:
            key: Cache key
        """
        with self._lock:
            if key in self._cache:
                del self._cache[key]
                logger.debug(f"Cache deleted for key: {key}")
    
    def clear(self) -> None:
        """Clear all cache entries."""
        with self._lock:
            self._cache.clear()
            logger.debug("Cache cleared")
    
    def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics.
        
        Returns:
            Dictionary with cache statistics
        """
        with self._lock:
            current_time = time.time()
            active_entries = sum(
                1 for _, timestamp in self._cache.values()
                if current_time - timestamp < self.ttl
            )
            return {
                "total_entries": len(self._cache),
                "active_entries": active_entries,
                "expired_entries": len(self._cache) - active_entries,
                "max_size": self.max_size,
                "ttl": self.ttl
            }


# Global operation cache instance
_global_cache = None


def get_operation_cache() -> OperationCache:
    """Get or create the global operation cache instance.
    
    Returns:
        OperationCache instance
    """
    global _global_cache
    
    if _global_cache is None:
        _global_cache = OperationCache(
            max_size=settings.cache_max_size,
            ttl=settings.cache_ttl
        )
    
    return _global_cache


def cached_operation(max_size: int = None, ttl: int = None):
    """Decorator for caching operation results.
    
    Args:
        max_size: Maximum cache size (uses settings if not provided)
        ttl: Cache TTL in seconds (uses settings if not provided)
        
    Returns:
        Decorator function
        
    Example:
        >>> @cached_operation(max_size=100, ttl=3600)
        ... def process_pdf(pdf_path):
        ...     # Process PDF
        ...     return result
    """
    def decorator(func: Callable) -> Callable:
        cache = OperationCache(
            max_size=max_size or settings.cache_max_size,
            ttl=ttl or settings.cache_ttl
        )
        
        @wraps(func)
        def wrapper(*args, **kwargs):
            # Create cache key from function name and arguments
            key_parts = [func.__name__]
            
            # Add file hash if first argument is a Path
            if args and isinstance(args[0], Path):
                key_parts.append(get_file_hash(args[0]))
            
            # Add other arguments to key
            for arg in args[1:]:
                key_parts.append(str(arg))
            
            for k, v in sorted(kwargs.items()):
                key_parts.append(f"{k}={v}")
            
            cache_key = ":".join(key_parts)
            
            # Try to get from cache
            cached_result = cache.get(cache_key)
            if cached_result is not None:
                return cached_result
            
            # Execute function and cache result
            result = func(*args, **kwargs)
            cache.set(cache_key, result)
            
            return result
        
        # Add cache control methods to wrapper
        wrapper.cache_clear = cache.clear
        wrapper.cache_delete = lambda *args, **kwargs: cache.delete(
            ":".join([func.__name__] + [get_file_hash(args[0])] + [str(arg) for arg in args[1:]])
        )
        wrapper.cache_stats = cache.get_stats
        
        return wrapper
    
    return decorator


def process_in_batches_parallel(
    total_items: int,
    batch_size: int,
    process_func: Callable,
    *args: Any,
    max_workers: int = None,
    **kwargs: Any
) -> List[Any]:
    """Process items in batches using parallel workers.
    
    Args:
        total_items: Total number of items to process
        batch_size: Number of items to process per batch
        process_func: Function to call for each batch
        *args: Additional arguments to pass to process_func
        max_workers: Maximum number of parallel workers
        **kwargs: Additional keyword arguments to pass to process_func
        
    Returns:
        List of results from all batches
    """
    from concurrent.futures import ThreadPoolExecutor, as_completed
    
    max_workers = max_workers or settings.max_workers
    results = []
    num_batches = (total_items + batch_size - 1) // batch_size
    
    logger.info(
        f"Processing {total_items} items in {num_batches} batches "
        f"with {max_workers} workers"
    )
    
    def process_batch(batch_num: int) -> Any:
        start_idx = batch_num * batch_size
        end_idx = min(start_idx + batch_size, total_items)
        
        logger.debug(
            f"Processing batch {batch_num + 1}/{num_batches}: "
            f"items {start_idx} to {end_idx}"
        )
        
        with memory_cleanup():
            return process_func(start_idx, end_idx, *args, **kwargs)
    
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = [
            executor.submit(process_batch, batch_num)
            for batch_num in range(num_batches)
        ]
        
        for future in as_completed(futures):
            try:
                batch_result = future.result()
                if batch_result is not None:
                    if isinstance(batch_result, list):
                        results.extend(batch_result)
                    else:
                        results.append(batch_result)
            except Exception as e:
                logger.error(f"Error in batch processing: {e}")
                raise
    
    logger.info(f"Completed processing {len(results)} items in parallel")
    return results


class PerformanceMetrics:
    """Container for performance metrics."""
    
    def __init__(self):
        self.metrics: Dict[str, List[Dict]] = {}
        self._lock = threading.Lock()
    
    def record(self, operation: str, metrics: Dict[str, Any]) -> None:
        """Record performance metrics for an operation.
        
        Args:
            operation: Operation name
            metrics: Metrics dictionary
        """
        with self._lock:
            if operation not in self.metrics:
                self.metrics[operation] = []
            
            metrics["timestamp"] = datetime.utcnow().isoformat()
            self.metrics[operation].append(metrics)
            
            # Keep only last 1000 metrics per operation
            if len(self.metrics[operation]) > 1000:
                self.metrics[operation] = self.metrics[operation][-1000:]
    
    def get_metrics(self, operation: str = None, limit: int = 100) -> List[Dict]:
        """Get performance metrics.
        
        Args:
            operation: Operation name (None for all operations)
            limit: Maximum number of metrics to return
            
        Returns:
            List of metrics
        """
        with self._lock:
            if operation:
                return self.metrics.get(operation, [])[-limit:]
            else:
                all_metrics = []
                for op_metrics in self.metrics.values():
                    all_metrics.extend(op_metrics)
                return all_metrics[-limit:]
    
    def get_summary(self, operation: str = None) -> Dict[str, Any]:
        """Get summary statistics for metrics.
        
        Args:
            operation: Operation name (None for all operations)
            
        Returns:
            Summary statistics
        """
        with self._lock:
            if operation:
                metrics = self.metrics.get(operation, [])
            else:
                metrics = []
                for op_metrics in self.metrics.values():
                    metrics.extend(op_metrics)
            
            if not metrics:
                return {}
            
            # Calculate statistics
            elapsed_times = [m.get("elapsed_time", 0) for m in metrics if "elapsed_time" in m]
            memory_usage = [m.get("memory_used_mb", 0) for m in metrics if "memory_used_mb" in m]
            
            summary = {
                "total_operations": len(metrics),
                "operation": operation or "all"
            }
            
            if elapsed_times:
                summary["time_stats"] = {
                    "min": min(elapsed_times),
                    "max": max(elapsed_times),
                    "avg": sum(elapsed_times) / len(elapsed_times),
                    "count": len(elapsed_times)
                }
            
            if memory_usage:
                summary["memory_stats"] = {
                    "min": min(memory_usage),
                    "max": max(memory_usage),
                    "avg": sum(memory_usage) / len(memory_usage),
                    "count": len(memory_usage)
                }
            
            return summary
    
    def clear(self, operation: str = None) -> None:
        """Clear metrics.
        
        Args:
            operation: Operation name (None for all operations)
        """
        with self._lock:
            if operation:
                self.metrics[operation] = []
            else:
                self.metrics.clear()


# Global performance metrics instance
_global_metrics = None


def get_performance_metrics() -> PerformanceMetrics:
    """Get or create the global performance metrics instance.
    
    Returns:
        PerformanceMetrics instance
    """
    global _global_metrics
    
    if _global_metrics is None:
        _global_metrics = PerformanceMetrics()
    
    return _global_metrics
