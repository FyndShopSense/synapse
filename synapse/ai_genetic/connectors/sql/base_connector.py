from abc import ABC, abstractmethod
from typing import Any, List, Dict


class BaseConnector(ABC):

    def __init__(self, credentials):
        self.credentials = credentials

    @abstractmethod
    async def connect(self, **kwargs):
        pass

    @abstractmethod
    async def verify_credentials(self, **kwargs):
        pass

    @abstractmethod
    async def list_tables(self) -> List[str]:
        pass

    @abstractmethod
    async def describe_table(self, table_name: str) -> List[Dict[str, Any]]:
        pass

    @abstractmethod
    async def execute_query(
        self, query: str, params: Dict[str, Any] = None
    ) -> List[Dict[str, Any]]:
        pass

    @abstractmethod
    async def close(self):
        pass
