from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from backend.storage.layout import ArtifactKind, StorageLayout
from backend.utils.json import dumps, write_json


@dataclass(slots=True)
class ArtifactStore:
    layout: StorageLayout

    def ensure(self) -> None:
        self.layout.ensure()

    def save_json(self, kind: ArtifactKind, name: str, value: Any) -> Path:
        path = self.layout.resolve(kind) / self._normalize_name(name, suffix=".json")
        return write_json(path, value)

    def save_text(self, kind: ArtifactKind, name: str, value: str) -> Path:
        path = self.layout.resolve(kind) / self._normalize_name(name, suffix=".txt")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(value, encoding="utf-8")
        return path

    def save_bytes(self, kind: ArtifactKind, name: str, value: bytes, *, suffix: str = ".bin") -> Path:
        path = self.layout.resolve(kind) / self._normalize_name(name, suffix=suffix)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(value)
        return path

    def save_png(self, kind: ArtifactKind, name: str, value: bytes) -> Path:
        return self.save_bytes(kind, name, value, suffix=".png")

    def save_model(self, kind: ArtifactKind, name: str, value: Any) -> Path:
        return self.save_json(kind, name, value)

    def save_document_snapshot(self, name: str, value: Any) -> Path:
        return self.save_json("normalized", name, value)

    def save_trace(self, name: str, value: Any) -> Path:
        return self.save_json("traces", name, value)

    def save_overlay(self, name: str, value: Any) -> Path:
        return self.save_json("overlays", name, value)

    def artifact_payload(self, value: Any) -> str:
        return dumps(value)

    @staticmethod
    def _normalize_name(name: str, *, suffix: str) -> str:
        candidate = name.strip().replace("/", "_")
        if not candidate.endswith(suffix):
            candidate += suffix
        return candidate
