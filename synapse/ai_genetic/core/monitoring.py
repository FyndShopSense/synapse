"""
Monitoring and metrics for AI Genetic library.

This module provides Prometheus metrics and monitoring capabilities
for tracking API calls and performance metrics.
"""

import asyncio
import inspect
import time
from functools import wraps
from typing import Any, Callable, Dict, Optional

from synapse.ai_genetic.core.logging import get_logger, log_api_call, set_request_id


class PrometheusMetrics:
    """
    Prometheus metrics collector for AI Genetic library.
    
    This class provides metrics for tracking API calls, response times,
    and error rates. It's designed to be easily integrable with
    existing Prometheus setups.
    """
    
    def __init__(self):
        self._metrics_available = False
        self._request_counter = None
        self._request_duration = None
        self._error_counter = None
        self._try_import_prometheus()
    
    def _try_import_prometheus(self):
        """Try to import Prometheus client libraries."""
        try:
            from prometheus_client import Counter, Histogram
            
            self._request_counter = Counter(
                'ai_genetic_requests_total',
                'Total number of AI Genetic requests',
                ['agent_name', 'method', 'status']
            )
            
            self._request_duration = Histogram(
                'ai_genetic_request_duration_seconds',
                'AI Genetic request duration in seconds',
                ['agent_name', 'method']
            )
            
            self._error_counter = Counter(
                'ai_genetic_errors_total',
                'Total number of AI Genetic errors',
                ['agent_name', 'error_type']
            )
            
            self._metrics_available = True
        except ImportError:
            # Prometheus client not available, metrics will be disabled
            pass
    
    def record_request(self, agent_name: str, method: str, status: str, duration: float = None):
        """Record a request metric."""
        if not self._metrics_available:
            return
        
        self._request_counter.labels(agent_name=agent_name, method=method, status=status).inc()
        
        if duration is not None and self._request_duration:
            self._request_duration.labels(agent_name=agent_name, method=method).observe(duration)
    
    def record_error(self, agent_name: str, error_type: str):
        """Record an error metric."""
        if not self._metrics_available:
            return
        
        self._error_counter.labels(agent_name=agent_name, error_type=error_type).inc()


# Global metrics instance
_metrics = PrometheusMetrics()


def monitor_api_call(
    agent_name: Optional[str] = None,
    method: str = "run",
    include_request_id: bool = True,
    log_request: bool = True,
    record_metrics: bool = True,
):
    """
    Decorator to monitor API calls with logging and metrics.
    
    Args:
        agent_name: Name of the agent (defaults to function name)
        method: Method name for metrics
        include_request_id: Whether to include request ID in logs
        log_request: Whether to log the API call
        record_metrics: Whether to record Prometheus metrics
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def async_wrapper(*args, **kwargs):
            # Extract agent name from self if available
            actual_agent_name = agent_name
            if not actual_agent_name and args and hasattr(args[0], 'name'):
                actual_agent_name = args[0].name
            
            # Generate or use existing request ID
            request_id = None
            if include_request_id:
                # Check if request_id is in config
                config = kwargs.get('data', {}) if 'data' in kwargs else {}
                if isinstance(config, dict):
                    request_id = config.get('request_id')
                
                if not request_id:
                    from synapse.ai_genetic.core.logging import generate_request_id
                    request_id = generate_request_id()
                
                set_request_id(request_id)
            
            start_time = time.time()
            status = "success"
            error = None
            
            try:
                logger = get_logger(f"ai_genetic.{actual_agent_name or func.__name__}")
                logger.info(
                    "Starting API call",
                    agent_name=actual_agent_name,
                    method=method,
                    request_id=request_id
                )
                
                result = await func(*args, **kwargs)
                
                duration = time.time() - start_time
                
                if log_request:
                    log_api_call(
                        method=method,
                        endpoint=f"{actual_agent_name}.{method}",
                        status_code=200,
                        duration=duration,
                        request_id=request_id,
                        logger_name=f"ai_genetic.{actual_agent_name or func.__name__}"
                    )
                
                if record_metrics:
                    _metrics.record_request(
                        agent_name=actual_agent_name or func.__name__,
                        method=method,
                        status=status,
                        duration=duration
                    )
                
                logger.info(
                    "API call completed",
                    agent_name=actual_agent_name,
                    method=method,
                    duration_ms=round(duration * 1000, 2),
                    request_id=request_id
                )
                
                return result
                
            except Exception as e:
                duration = time.time() - start_time
                status = "error"
                error = e
                
                logger = get_logger(f"ai_genetic.{actual_agent_name or func.__name__}")
                logger.error(
                    "API call failed",
                    agent_name=actual_agent_name,
                    method=method,
                    duration_ms=round(duration * 1000, 2),
                    error=str(e),
                    error_type=type(e).__name__,
                    request_id=request_id,
                    exc_info=True
                )
                
                if log_request:
                    log_api_call(
                        method=method,
                        endpoint=f"{actual_agent_name}.{method}",
                        status_code=500,
                        duration=duration,
                        request_id=request_id,
                        extra={"error": str(e), "error_type": type(e).__name__},
                        logger_name=f"ai_genetic.{actual_agent_name or func.__name__}"
                    )
                
                if record_metrics:
                    _metrics.record_request(
                        agent_name=actual_agent_name or func.__name__,
                        method=method,
                        status=status,
                        duration=duration
                    )
                    _metrics.record_error(
                        agent_name=actual_agent_name or func.__name__,
                        error_type=type(e).__name__
                    )
                
                raise
            
            finally:
                if include_request_id:
                    from synapse.ai_genetic.core.logging import clear_request_id
                    clear_request_id()

        @wraps(func)
        async def async_generator_wrapper(*args, **kwargs):
            # Extract agent name from self if available
            actual_agent_name = agent_name
            if not actual_agent_name and args and hasattr(args[0], 'name'):
                actual_agent_name = args[0].name
            
            # Generate or use existing request ID
            request_id = None
            if include_request_id:
                # Check if request_id is in config
                config = kwargs.get('data', {}) if 'data' in kwargs else {}
                if isinstance(config, dict):
                    request_id = config.get('request_id')
                
                if not request_id:
                    from synapse.ai_genetic.core.logging import generate_request_id
                    request_id = generate_request_id()
                
                set_request_id(request_id)
            
            start_time = time.time()
            status = "success"
            error = None
            item_count = 0
            
            logger = get_logger(f"ai_genetic.{actual_agent_name or func.__name__}")
            logger.info(
                "Starting API call (async generator)",
                agent_name=actual_agent_name,
                method=method,
                request_id=request_id
            )
            
            try:
                async for item in func(*args, **kwargs):
                    item_count += 1
                    yield item
                
                duration = time.time() - start_time
                
                if log_request:
                    log_api_call(
                        method=method,
                        endpoint=f"{actual_agent_name}.{method}",
                        status_code=200,
                        duration=duration,
                        request_id=request_id,
                        extra={"items_yielded": item_count},
                        logger_name=f"ai_genetic.{actual_agent_name or func.__name__}"
                    )
                
                if record_metrics:
                    _metrics.record_request(
                        agent_name=actual_agent_name or func.__name__,
                        method=method,
                        status=status,
                        duration=duration
                    )
                
                logger.info(
                    "API call completed (async generator)",
                    agent_name=actual_agent_name,
                    method=method,
                    duration_ms=round(duration * 1000, 2),
                    items_yielded=item_count,
                    request_id=request_id
                )
                
            except Exception as e:
                duration = time.time() - start_time
                status = "error"
                error = e
                
                logger.error(
                    "API call failed (async generator)",
                    agent_name=actual_agent_name,
                    method=method,
                    duration_ms=round(duration * 1000, 2),
                    items_yielded=item_count,
                    error=str(e),
                    error_type=type(e).__name__,
                    request_id=request_id,
                    exc_info=True
                )
                
                if log_request:
                    log_api_call(
                        method=method,
                        endpoint=f"{actual_agent_name}.{method}",
                        status_code=500,
                        duration=duration,
                        request_id=request_id,
                        extra={"error": str(e), "error_type": type(e).__name__, "items_yielded": item_count},
                        logger_name=f"ai_genetic.{actual_agent_name or func.__name__}"
                    )
                
                if record_metrics:
                    _metrics.record_request(
                        agent_name=actual_agent_name or func.__name__,
                        method=method,
                        status=status,
                        duration=duration
                    )
                    _metrics.record_error(
                        agent_name=actual_agent_name or func.__name__,
                        error_type=type(e).__name__
                    )
                
                raise
            
            finally:
                if include_request_id:
                    from synapse.ai_genetic.core.logging import clear_request_id
                    clear_request_id()
        
        @wraps(func)
        def sync_wrapper(*args, **kwargs):
            # Extract agent name from self if available
            actual_agent_name = agent_name
            if not actual_agent_name and args and hasattr(args[0], 'name'):
                actual_agent_name = args[0].name
            
            # Generate or use existing request ID
            request_id = None
            if include_request_id:
                # Check if request_id is in config
                config = kwargs.get('data', {}) if 'data' in kwargs else {}
                if isinstance(config, dict):
                    request_id = config.get('request_id')
                
                if not request_id:
                    from synapse.ai_genetic.core.logging import generate_request_id
                    request_id = generate_request_id()
                
                set_request_id(request_id)
            
            start_time = time.time()
            status = "success"
            error = None
            
            try:
                logger = get_logger(f"ai_genetic.{actual_agent_name or func.__name__}")
                logger.info(
                    "Starting API call",
                    agent_name=actual_agent_name,
                    method=method,
                    request_id=request_id
                )
                
                result = func(*args, **kwargs)
                
                duration = time.time() - start_time
                
                if log_request:
                    log_api_call(
                        method=method,
                        endpoint=f"{actual_agent_name}.{method}",
                        status_code=200,
                        duration=duration,
                        request_id=request_id,
                        logger_name=f"ai_genetic.{actual_agent_name or func.__name__}"
                    )
                
                if record_metrics:
                    _metrics.record_request(
                        agent_name=actual_agent_name or func.__name__,
                        method=method,
                        status=status,
                        duration=duration
                    )
                
                logger.info(
                    "API call completed",
                    agent_name=actual_agent_name,
                    method=method,
                    duration_ms=round(duration * 1000, 2),
                    request_id=request_id
                )
                
                return result
                
            except Exception as e:
                duration = time.time() - start_time
                status = "error"
                error = e
                
                logger = get_logger(f"ai_genetic.{actual_agent_name or func.__name__}")
                logger.error(
                    "API call failed",
                    agent_name=actual_agent_name,
                    method=method,
                    duration_ms=round(duration * 1000, 2),
                    error=str(e),
                    error_type=type(e).__name__,
                    request_id=request_id,
                    exc_info=True
                )
                
                if log_request:
                    log_api_call(
                        method=method,
                        endpoint=f"{actual_agent_name}.{method}",
                        status_code=500,
                        duration=duration,
                        request_id=request_id,
                        extra={"error": str(e), "error_type": type(e).__name__},
                        logger_name=f"ai_genetic.{actual_agent_name or func.__name__}"
                    )
                
                if record_metrics:
                    _metrics.record_request(
                        agent_name=actual_agent_name or func.__name__,
                        method=method,
                        status=status,
                        duration=duration
                    )
                    _metrics.record_error(
                        agent_name=actual_agent_name or func.__name__,
                        error_type=type(e).__name__
                    )
                
                raise
            
            finally:
                if include_request_id:
                    from synapse.ai_genetic.core.logging import clear_request_id
                    clear_request_id()
        
        # Return appropriate wrapper based on function type
        if asyncio.iscoroutinefunction(func):
            # Check if it's an async generator function
            if inspect.isasyncgenfunction(func):
                return async_generator_wrapper
            else:
                return async_wrapper
        else:
            return sync_wrapper
    
    return decorator


def get_metrics() -> PrometheusMetrics:
    """Get the global metrics instance."""
    return _metrics 