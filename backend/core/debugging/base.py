from __future__ import annotations

from abc import ABC, abstractmethod

from backend.models import ParseTrace


class TraceSink(ABC):
    @abstractmethod
    async def emit(self, trace: ParseTrace) -> None:
        raise NotImplementedError
