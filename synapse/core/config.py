"""
Configuration management for Synapse library.

Provides centralized configuration for database, Redis, Temporal, and more.
"""

import os
from typing import Any, Dict, Optional, Union


class SynapseConfig:
    """
    Configuration class for Synapse library.

    Provides centralized configuration for all services.
    External services can pass their own URLs and settings.

    Example:
        config = SynapseConfig({
            "database_url": "postgresql+asyncpg://...",
            "redis_url": "redis://localhost:6379",
            "temporal_host": "localhost:7233",
            "temporal_namespace": "default",
            "temporal_task_queue": "streaming-tasks",
        })

        # Or use environment variables
        config = SynapseConfig.from_env()
    """

    # Default values
    DEFAULT_REDIS_URL = "redis://localhost:6379"
    DEFAULT_TEMPORAL_HOST = "localhost:7233"
    DEFAULT_TEMPORAL_NAMESPACE = "default"
    DEFAULT_TEMPORAL_TASK_QUEUE = "streaming-tasks"
    DEFAULT_STREAM_TIMEOUT = 300
    DEFAULT_STREAM_EXPIRY = 3600

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        Initialize SynapseConfig.

        Args:
            config: Dictionary containing configuration options
        """
        self.config = config or {}
        self._logging_configured = False

    @classmethod
    def from_env(cls, prefix: str = "SYNAPSE_") -> "SynapseConfig":
        """
        Create config from environment variables.

        Args:
            prefix: Prefix for environment variables (default: SYNAPSE_)

        Environment variables:
            SYNAPSE_DATABASE_URL or DATABASE_URL
            SYNAPSE_REDIS_URL or REDIS_URL
            SYNAPSE_TEMPORAL_HOST or TEMPORAL_HOST
            SYNAPSE_TEMPORAL_NAMESPACE
            SYNAPSE_TEMPORAL_TASK_QUEUE
            SYNAPSE_MODEL_NAME
            SYNAPSE_OPENAI_API_KEY or OPENAI_API_KEY
            SYNAPSE_ANTHROPIC_API_KEY or ANTHROPIC_API_KEY

        Returns:
            SynapseConfig instance
        """
        config = {}

        # Database URL
        config["database_url"] = (
            os.environ.get(f"{prefix}DATABASE_URL")
            or os.environ.get("DATABASE_URL")
        )

        # Redis URL
        config["redis_url"] = (
            os.environ.get(f"{prefix}REDIS_URL")
            or os.environ.get("REDIS_URL")
            or cls.DEFAULT_REDIS_URL
        )

        # Temporal settings
        config["temporal_host"] = (
            os.environ.get(f"{prefix}TEMPORAL_HOST")
            or os.environ.get("TEMPORAL_HOST")
            or cls.DEFAULT_TEMPORAL_HOST
        )
        config["temporal_namespace"] = (
            os.environ.get(f"{prefix}TEMPORAL_NAMESPACE")
            or cls.DEFAULT_TEMPORAL_NAMESPACE
        )
        config["temporal_task_queue"] = (
            os.environ.get(f"{prefix}TEMPORAL_TASK_QUEUE")
            or cls.DEFAULT_TEMPORAL_TASK_QUEUE
        )

        # Model settings
        config["model_name"] = os.environ.get(f"{prefix}MODEL_NAME")

        # API keys
        config["openai_api_key"] = (
            os.environ.get(f"{prefix}OPENAI_API_KEY")
            or os.environ.get("OPENAI_API_KEY")
        )
        config["anthropic_api_key"] = (
            os.environ.get(f"{prefix}ANTHROPIC_API_KEY")
            or os.environ.get("ANTHROPIC_API_KEY")
        )

        # Stream settings
        if os.environ.get(f"{prefix}STREAM_TIMEOUT"):
            config["stream_timeout"] = int(os.environ.get(f"{prefix}STREAM_TIMEOUT"))
        if os.environ.get(f"{prefix}STREAM_EXPIRY"):
            config["stream_expiry"] = int(os.environ.get(f"{prefix}STREAM_EXPIRY"))

        # Remove None values
        config = {k: v for k, v in config.items() if v is not None}

        return cls(config)

    # Database
    @property
    def database_url(self) -> Optional[str]:
        """Get database URL."""
        return self.config.get("database_url")

    # Redis
    @property
    def redis_url(self) -> str:
        """Get Redis URL."""
        return self.config.get("redis_url", self.DEFAULT_REDIS_URL)

    @property
    def redis_db(self) -> int:
        """Get Redis database number."""
        return self.config.get("redis_db", 0)

    # Temporal
    @property
    def temporal_host(self) -> str:
        """Get Temporal server host."""
        return self.config.get("temporal_host", self.DEFAULT_TEMPORAL_HOST)

    @property
    def temporal_namespace(self) -> str:
        """Get Temporal namespace."""
        return self.config.get("temporal_namespace", self.DEFAULT_TEMPORAL_NAMESPACE)

    @property
    def temporal_task_queue(self) -> str:
        """Get Temporal task queue name."""
        return self.config.get("temporal_task_queue", self.DEFAULT_TEMPORAL_TASK_QUEUE)

    # Streaming
    @property
    def stream_timeout(self) -> int:
        """Get stream timeout in seconds."""
        return self.config.get("stream_timeout", self.DEFAULT_STREAM_TIMEOUT)

    @property
    def stream_expiry(self) -> int:
        """Get stream expiry in seconds."""
        return self.config.get("stream_expiry", self.DEFAULT_STREAM_EXPIRY)

    # Model
    @property
    def model_name(self) -> Optional[str]:
        """Get model name."""
        return self.config.get("model_name")

    # API Keys
    @property
    def openai_api_key(self) -> Optional[str]:
        """Get OpenAI API key."""
        return self.config.get("openai_api_key")

    @property
    def anthropic_api_key(self) -> Optional[str]:
        """Get Anthropic API key."""
        return self.config.get("anthropic_api_key")

    # GCP / Vertex AI
    @property
    def gcp_project_id(self) -> Optional[str]:
        """Get GCP project ID for Vertex AI."""
        return self.config.get("gcp_project_id")

    @property
    def cloud_ml_region(self) -> Optional[str]:
        """Get Cloud ML region for Vertex AI."""
        return self.config.get("cloud_ml_region")

    # Generic accessors
    def get(self, key: str, default: Any = None) -> Any:
        """Get a configuration value."""
        return self.config.get(key, default)

    def set(self, key: str, value: Any) -> None:
        """Set a configuration value."""
        self.config[key] = value

    def update(self, config: Dict[str, Any]) -> None:
        """Update configuration with new values."""
        self.config.update(config)

    def get_request_id(self) -> Optional[str]:
        """Get request ID from config if available."""
        return self.config.get("request_id")

    def set_request_id(self, request_id: str) -> None:
        """Set request ID in config."""
        self.config["request_id"] = request_id

    # Logging
    def is_logging_configured(self) -> bool:
        """Check if logging has been configured."""
        return self._logging_configured

    def configure_logging(
        self,
        log_level: Union[str, int] = "INFO",
        enable_console_output: bool = True,
        enable_json_output: bool = False,
    ) -> None:
        """
        Configure logging for the library.

        Args:
            log_level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
            enable_console_output: Whether to enable console logging
            enable_json_output: Whether to output logs in JSON format
        """
        from synapse.core.logging import configure_logging

        logging_config = self.config.get("logging", {})

        if log_level == "INFO" and "log_level" in logging_config:
            log_level = logging_config["log_level"]

        configure_logging(
            log_level=log_level,
            enable_console_output=enable_console_output,
            enable_json_output=enable_json_output,
        )

        self._logging_configured = True

    def auto_configure_logging(self) -> None:
        """Automatically configure logging using values from config."""
        if self._logging_configured:
            return

        logging_config = self.config.get("logging", {})

        log_level = logging_config.get("log_level", "INFO")
        enable_console_output = logging_config.get("enable_console_output", True)
        enable_json_output = logging_config.get("enable_json_output", False)

        self.configure_logging(
            log_level=log_level,
            enable_console_output=enable_console_output,
            enable_json_output=enable_json_output,
        )

    def to_dict(self) -> Dict[str, Any]:
        """Export config as dictionary."""
        return self.config.copy()

    def __repr__(self) -> str:
        """String representation."""
        return (
            f"SynapseConfig(database={bool(self.database_url)}, "
            f"redis={self.redis_url}, temporal={self.temporal_host})"
        )


def create_config(
    database_url: Optional[str] = None,
    redis_url: Optional[str] = None,
    temporal_host: Optional[str] = None,
    temporal_namespace: Optional[str] = None,
    temporal_task_queue: Optional[str] = None,
    model_name: Optional[str] = None,
    openai_api_key: Optional[str] = None,
    anthropic_api_key: Optional[str] = None,
    gcp_project_id: Optional[str] = None,
    cloud_ml_region: Optional[str] = None,
    request_id: Optional[str] = None,
    logging_config: Optional[Dict[str, Any]] = None,
    **kwargs
) -> SynapseConfig:
    """
    Create a configuration object with common settings.

    Args:
        database_url: PostgreSQL connection URL
        redis_url: Redis connection URL
        temporal_host: Temporal server host
        temporal_namespace: Temporal namespace
        temporal_task_queue: Temporal task queue name
        model_name: Name of the model to use
        openai_api_key: OpenAI API key
        anthropic_api_key: Anthropic API key
        gcp_project_id: GCP project ID for Vertex AI
        cloud_ml_region: Cloud ML region for Vertex AI
        request_id: Optional request ID for tracking
        logging_config: Optional logging configuration
        **kwargs: Additional configuration options

    Returns:
        Configured SynapseConfig instance

    Example:
        config = create_config(
            database_url="postgresql+asyncpg://localhost/mydb",
            redis_url="redis://localhost:6379",
            temporal_host="localhost:7233",
        )
    """
    config = {**kwargs}

    if database_url:
        config["database_url"] = database_url
    if redis_url:
        config["redis_url"] = redis_url
    if temporal_host:
        config["temporal_host"] = temporal_host
    if temporal_namespace:
        config["temporal_namespace"] = temporal_namespace
    if temporal_task_queue:
        config["temporal_task_queue"] = temporal_task_queue
    if model_name:
        config["model_name"] = model_name
    if openai_api_key:
        config["openai_api_key"] = openai_api_key
    if anthropic_api_key:
        config["anthropic_api_key"] = anthropic_api_key
    if gcp_project_id:
        config["gcp_project_id"] = gcp_project_id
    if cloud_ml_region:
        config["cloud_ml_region"] = cloud_ml_region
    if request_id:
        config["request_id"] = request_id
    if logging_config:
        config["logging"] = logging_config

    return SynapseConfig(config)
