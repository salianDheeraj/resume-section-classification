from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Generic, TypeVar

DocumentT = TypeVar("DocumentT")


from backend.core.validation import ValidationMode

@dataclass(slots=True)
class PipelineContext:
    run_id: str
    parser_version: str
    storage_root: Path
    metadata: dict[str, Any] = field(default_factory=dict)
    validation_mode: ValidationMode = ValidationMode.OFF
    violations: list[Any] = field(default_factory=list)


class PipelineStage(ABC, Generic[DocumentT]):
    name: str = "pipeline-stage"

    @abstractmethod
    async def run(self, document: DocumentT, context: PipelineContext) -> DocumentT:
        raise NotImplementedError
