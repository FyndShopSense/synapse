"""
Logging utilities for Synapse library.

Provides structured logging with request ID tracking support.
"""

import logging
import sys
import uuid
from contextvars import ContextVar
from typing import Any, Optional, Union

import structlog

_request_id_var: ContextVar[Optional[str]] = ContextVar("request_id", default=None)
_logging_configured = False


def generate_request_id() -> str:
    """Generate a unique request ID."""
    return str(uuid.uuid4())


def set_request_id(request_id: str) -> None:
    """Set the request ID in the current context."""
    _request_id_var.set(request_id)


def get_request_id() -> Optional[str]:
    """Get the request ID from the current context."""
    return _request_id_var.get()


def add_request_id(
    logger: structlog.typing.WrappedLogger,
    method_name: str,
    event_dict: dict,
) -> dict:
    """Add request ID to log event if available."""
    request_id = get_request_id()
    if request_id:
        event_dict["request_id"] = request_id
    return event_dict


def configure_logging(
    log_level: Union[str, int] = "INFO",
    enable_console_output: bool = True,
    enable_json_output: bool = False,
) -> None:
    """
    Configure structured logging for the library.

    Args:
        log_level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        enable_console_output: Whether to enable console logging
        enable_json_output: Whether to output logs in JSON format
    """
    global _logging_configured

    if _logging_configured:
        return

    if isinstance(log_level, str):
        log_level = getattr(logging, log_level.upper(), logging.INFO)

    # Shared processors for all loggers
    shared_processors = [
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        add_request_id,
        structlog.processors.StackInfoRenderer(),
        structlog.processors.UnicodeDecoder(),
    ]

    if enable_json_output:
        renderer = structlog.processors.JSONRenderer()
    else:
        renderer = structlog.dev.ConsoleRenderer(colors=True)

    # Configure structlog to use stdlib logging
    structlog.configure(
        processors=shared_processors + [
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        wrapper_class=structlog.stdlib.BoundLogger,
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )

    if enable_console_output:
        handler = logging.StreamHandler(sys.stdout)
        handler.setLevel(log_level)

        formatter = structlog.stdlib.ProcessorFormatter(
            processor=renderer,
            foreign_pre_chain=shared_processors,
        )
        handler.setFormatter(formatter)

        root_logger = logging.getLogger()
        # Remove existing handlers to avoid duplicates
        root_logger.handlers.clear()
        root_logger.addHandler(handler)
        root_logger.setLevel(log_level)

    _logging_configured = True


def get_logger(name: str = None) -> structlog.stdlib.BoundLogger:
    """
    Get a configured logger instance.

    Args:
        name: Logger name (usually module name)

    Returns:
        Configured structlog BoundLogger
    """
    global _logging_configured

    if not _logging_configured:
        configure_logging()

    return structlog.get_logger(name)
