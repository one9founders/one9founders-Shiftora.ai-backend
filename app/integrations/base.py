from abc import ABC, abstractmethod
from typing import Any, Dict, Optional


class BaseIntegration(ABC):
    provider: str = None

    def __init__(self, credentials: Dict[str, Any], settings: Dict[str, Any] = None):
        self.credentials = credentials
        self.settings = settings or {}
        self._client = None

    @abstractmethod
    async def connect(self) -> bool:
        pass

    @abstractmethod
    async def disconnect(self) -> bool:
        pass

    @abstractmethod
    async def test_connection(self) -> Dict[str, Any]:
        pass

    @abstractmethod
    async def refresh_tokens(self) -> Dict[str, Any]:
        pass

    def get_access_token(self) -> Optional[str]:
        return self.credentials.get("access_token")

    def get_refresh_token(self) -> Optional[str]:
        return self.credentials.get("refresh_token")
