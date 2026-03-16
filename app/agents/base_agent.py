from abc import ABC, abstractmethod

class BaseAgent(ABC):
    @abstractmethod
    def can_handle(self, message: str) -> bool:
        pass

    @abstractmethod
    def handle(self, message: str, db_id: str = "", **kwargs) -> str:
        pass
