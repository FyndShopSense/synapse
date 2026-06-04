"""
Logging configuration for AI Genetic library.

This module provides a centralized logging system using structlog with Sentry integration.
It's designed to be handler-independent and easily integrable into any application.
"""

import logging
import sys
import uuid
from contextvars import ContextVar
from typing import Any, Dict, Optional, Union

import structlog
from sentry_sdk import capture_exception, capture_message, set_context, set_tag
from sentry_sdk.integrations.logging import LoggingIntegration

# Context variable to store request ID across async operations
REQUEST_ID_CONTEXT: ContextVar[Optional[str]] = ContextVar("request_id", default=None)

# Global logger instance
_logger: Optional[structlog.stdlib.BoundLogger] = None


class AIGeneticLogger:
    """
    Centralized logger for AI Genetic library.
    
    This class provides a unified logging interface that works with structlog
    and integrates with Sentry for error tracking.
    """
    
    def __init__(self, name: str = "ai_genetic"):
        self.name = name
        self._logger = None
        self._configured = False
    
    def configure(
        self,
        log_level: Union[str, int] = "INFO",
        sentry_dsn: Optional[str] = None,
        sentry_environment: Optional[str] = None,
        sentry_release: Optional[str] = None,
        enable_console_output: bool = True,
        enable_json_output: bool = False,
        custom_processors: Optional[list] = None,
    ) -> None:
        """
        Configure the logging system.
        
        Args:
            log_level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
            sentry_dsn: Sentry DSN for error tracking
            sentry_environment: Environment name for Sentry
            sentry_release: Release version for Sentry
            enable_console_output: Whether to enable console logging
            enable_json_output: Whether to output logs in JSON format
            custom_processors: Custom structlog processors
        """
        if self._configured:
            return
        
        # Configure Sentry if DSN is provided
        if sentry_dsn:
            self._configure_sentry(sentry_dsn, sentry_environment, sentry_release)
        
        # Configure structlog
        self._configure_structlog(
            log_level, enable_console_output, enable_json_output, custom_processors
        )
        
        self._configured = True
    
    def _configure_sentry(
        self, dsn: str, environment: Optional[str] = None, release: Optional[str] = None
    ) -> None:
        """Configure Sentry integration."""
        import sentry_sdk
        
        sentry_logging = LoggingIntegration(
            level=logging.INFO,
            event_level=logging.ERROR,
        )
        
        sentry_sdk.init(
            dsn=dsn,
            environment=environment,
            release=release,
            integrations=[sentry_logging],
            traces_sample_rate=0.1,
        )
    
    def _configure_structlog(
        self,
        log_level: Union[str, int],
        enable_console_output: bool,
        enable_json_output: bool,
        custom_processors: Optional[list],
    ) -> None:
        """Configure structlog with appropriate processors."""
        processors = [
            structlog.stdlib.filter_by_level,
            structlog.stdlib.add_logger_name,
            structlog.stdlib.add_log_level,
            structlog.stdlib.PositionalArgumentsFormatter(),
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            self._add_request_id_processor,
            structlog.processors.UnicodeDecoder(),
        ]
        
        if custom_processors:
            processors.extend(custom_processors)
        
        if enable_json_output:
            processors.append(structlog.processors.JSONRenderer())
        else:
            processors.append(structlog.dev.ConsoleRenderer())
        
        structlog.configure(
            processors=processors,
            context_class=dict,
            logger_factory=structlog.stdlib.LoggerFactory(),
            wrapper_class=structlog.stdlib.BoundLogger,
            cache_logger_on_first_use=True,
        )
        
        # Configure standard library logging
        logging.basicConfig(
            format="%(message)s",
            stream=sys.stdout if enable_console_output else None,
            level=getattr(logging, log_level.upper()) if isinstance(log_level, str) else log_level,
        )
    
    def _add_request_id_processor(self, logger, method_name, event_dict):
        """Add request ID to log entries."""
        request_id = REQUEST_ID_CONTEXT.get()
        if request_id:
            event_dict["request_id"] = request_id
        return event_dict
    
    def get_logger(self, name: Optional[str] = None) -> structlog.stdlib.BoundLogger:
        """Get a configured logger instance."""
        if not self._configured:
            # Auto-configure with defaults if not configured
            self.configure()
        
        logger_name = name or self.name
        return structlog.get_logger(logger_name)
    
    def set_request_id(self, request_id: str) -> None:
        """Set the request ID for the current context."""
        REQUEST_ID_CONTEXT.set(request_id)
        # Also set it in Sentry context
        set_tag("request_id", request_id)
        set_context("request_id", {"id": request_id})
    
    def clear_request_id(self) -> None:
        """Clear the request ID from the current context."""
        REQUEST_ID_CONTEXT.set(None)


# Global logger instance
_ai_genetic_logger = AIGeneticLogger()


def get_logger(name: Optional[str] = None) -> structlog.stdlib.BoundLogger:
    """
    Get a configured logger instance.
    
    Args:
        name: Optional logger name
        
    Returns:
        Configured structlog logger
    """
    return _ai_genetic_logger.get_logger(name)


def configure_logging(
    log_level: Union[str, int] = "INFO",
    sentry_dsn: Optional[str] = None,
    sentry_environment: Optional[str] = None,
    sentry_release: Optional[str] = None,
    enable_console_output: bool = True,
    enable_json_output: bool = False,
    custom_processors: Optional[list] = None,
) -> None:
    """
    Configure the global logging system.
    
    This function should be called once at application startup.
    """
    _ai_genetic_logger.configure(
        log_level=log_level,
        sentry_dsn=sentry_dsn,
        sentry_environment=sentry_environment,
        sentry_release=sentry_release,
        enable_console_output=enable_console_output,
        enable_json_output=enable_json_output,
        custom_processors=custom_processors,
    )


def set_request_id(request_id: str) -> None:
    """Set the request ID for the current context."""
    _ai_genetic_logger.set_request_id(request_id)


def clear_request_id() -> None:
    """Clear the request ID from the current context."""
    _ai_genetic_logger.clear_request_id()


def generate_request_id() -> str:
    """Generate a unique request ID."""
    return str(uuid.uuid4())


def log_error(
    message: str,
    error: Optional[Exception] = None,
    extra: Optional[Dict[str, Any]] = None,
    logger_name: Optional[str] = None,
) -> None:
    """
    Log an error with optional Sentry integration.
    
    Args:
        message: Error message
        error: Exception object
        extra: Additional context data
        logger_name: Optional logger name
    """
    logger = get_logger(logger_name)
    
    # Prepare log data
    log_data = {"message": message}
    if extra:
        log_data.update(extra)
    
    if error:
        log_data["error"] = str(error)
        log_data["error_type"] = type(error).__name__
        logger.error("Error occurred", **log_data, exc_info=True)
        
        # Send to Sentry
        capture_exception(error)
    else:
        logger.error("Error occurred", **log_data)
        capture_message(message, level="error")


def log_api_call(
    method: str,
    endpoint: str,
    status_code: Optional[int] = None,
    duration: Optional[float] = None,
    request_id: Optional[str] = None,
    extra: Optional[Dict[str, Any]] = None,
    logger_name: Optional[str] = None,
) -> None:
    """
    Log API call information with stack trace in a single line.
    
    Args:
        method: HTTP method
        endpoint: API endpoint
        status_code: HTTP status code
        duration: Request duration in seconds
        request_id: Request ID
        extra: Additional context data
        logger_name: Optional logger name
    """
    logger = get_logger(logger_name)
    
    log_data = {
        "method": method,
        "endpoint": endpoint,
        "request_id": request_id or REQUEST_ID_CONTEXT.get(),
    }
    
    if status_code is not None:
        log_data["status_code"] = status_code
    
    if duration is not None:
        log_data["duration_ms"] = round(duration * 1000, 2)
    
    if extra:
        log_data.update(extra)
    
    logger.info("API call", **log_data) 