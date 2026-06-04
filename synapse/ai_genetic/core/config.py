"""
Configuration management for AI Genetic library.

This module provides configuration utilities for logging, monitoring,
and other library settings.
"""

from typing import Any, Dict, Optional, Union

from synapse.ai_genetic.core.logging import configure_logging


class AIGeneticConfig:
    """
    Configuration class for AI Genetic library.
    
    This class provides a centralized way to configure logging,
    monitoring, and other library settings.
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self._logging_configured = False
    
    def configure_logging(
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
        Configure logging for the library.
        
        Args:
            log_level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
            sentry_dsn: Sentry DSN for error tracking
            sentry_environment: Environment name for Sentry
            sentry_release: Release version for Sentry
            enable_console_output: Whether to enable console logging
            enable_json_output: Whether to output logs in JSON format
            custom_processors: Custom structlog processors
        """
        # Check if logging config is already in the main config
        logging_config = self.config.get('logging', {})
        
        # Use config values if not explicitly provided
        if sentry_dsn is None:
            sentry_dsn = logging_config.get('sentry_dsn')
        
        if sentry_environment is None:
            sentry_environment = logging_config.get('sentry_environment')
        
        if sentry_release is None:
            sentry_release = logging_config.get('sentry_release')
        
        if log_level == "INFO" and 'log_level' in logging_config:
            log_level = logging_config['log_level']
        
        if enable_console_output and 'enable_console_output' in logging_config:
            enable_console_output = logging_config['enable_console_output']
        
        if enable_json_output and 'enable_json_output' in logging_config:
            enable_json_output = logging_config['enable_json_output']
        
        configure_logging(
            log_level=log_level,
            sentry_dsn=sentry_dsn,
            sentry_environment=sentry_environment,
            sentry_release=sentry_release,
            enable_console_output=enable_console_output,
            enable_json_output=enable_json_output,
            custom_processors=custom_processors,
        )
        
        self._logging_configured = True
    
    def get(self, key: str, default: Any = None) -> Any:
        """Get a configuration value."""
        return self.config.get(key, default)
    
    def set(self, key: str, value: Any) -> None:
        """Set a configuration value."""
        self.config[key] = value
    
    def get_request_id(self) -> Optional[str]:
        """Get request ID from config if available."""
        return self.config.get('request_id')
    
    def set_request_id(self, request_id: str) -> None:
        """Set request ID in config."""
        self.config['request_id'] = request_id
    
    def is_logging_configured(self) -> bool:
        """Check if logging has been configured."""
        return self._logging_configured

    def auto_configure_logging(self) -> None:
        """
        Automatically configure logging using values from config.logging.
        
        This method will use the logging configuration from self.config['logging']
        if available, otherwise use sensible defaults.
        """
        if self._logging_configured:
            return
        
        # Get logging config from the main config
        logging_config = self.config.get('logging', {})
        
        # Extract values with defaults
        log_level = logging_config.get('log_level', 'INFO')
        sentry_dsn = logging_config.get('sentry_dsn')
        sentry_environment = logging_config.get('sentry_environment')
        sentry_release = logging_config.get('sentry_release')
        enable_console_output = logging_config.get('enable_console_output', True)
        enable_json_output = logging_config.get('enable_json_output', False)
        custom_processors = logging_config.get('custom_processors')
        
        # Call the main configure_logging method with extracted values
        self.configure_logging(
            log_level=log_level,
            sentry_dsn=sentry_dsn,
            sentry_environment=sentry_environment,
            sentry_release=sentry_release,
            enable_console_output=enable_console_output,
            enable_json_output=enable_json_output,
            custom_processors=custom_processors,
        )


def create_config(
    model_name: str,
    openai_api_key: str,
    request_id: Optional[str] = None,
    logging_config: Optional[Dict[str, Any]] = None,
    **kwargs
) -> AIGeneticConfig:
    """
    Create a configuration object with common settings.
    
    Args:
        model_name: Name of the model to use
        openai_api_key: OpenAI API key
        request_id: Optional request ID for tracking
        logging_config: Optional logging configuration
        **kwargs: Additional configuration options
        
    Returns:
        Configured AIGeneticConfig instance
    """
    config = {
        "model_name": model_name,
        "openai_api_key": openai_api_key,
        **kwargs
    }
    
    if request_id:
        config["request_id"] = request_id
    
    if logging_config:
        config["logging"] = logging_config
    
    return AIGeneticConfig(config)


def auto_configure_logging(config: AIGeneticConfig) -> None:
    """
    Automatically configure logging if not already configured.
    
    This function will configure logging using values from config.logging
    if available, otherwise use sensible defaults.
    """
    if not config.is_logging_configured():
        config.auto_configure_logging() 