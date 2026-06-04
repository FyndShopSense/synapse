"""
Synapse Core Module

Provides configuration, logging, database handling, and base DAO classes.
"""

from synapse.core.config import SynapseConfig, create_config
from synapse.core.logging import (
    get_logger,
    configure_logging,
    generate_request_id,
    set_request_id,
    get_request_id,
)
from synapse.core.database import ConnectionHandler
from synapse.core.base_dao import BaseDAO
from synapse.core.factory import SynapseFactory, Synapse

__all__ = [
    "SynapseConfig",
    "create_config",
    "get_logger",
    "configure_logging",
    "generate_request_id",
    "set_request_id",
    "get_request_id",
    "ConnectionHandler",
    "BaseDAO",
    "SynapseFactory",
    "Synapse",
]
