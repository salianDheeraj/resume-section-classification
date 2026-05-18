from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

ArtifactKind = Literal["raw", "normalized", "traces", "overlays", "audits"]


@dataclass(slots=True)
class StorageLayout:
    root: Path = Path.home() / "resume-artifact-store"

    @property
    def artifacts_dir(self) -> Path:
        return self.root

    @property
    def raw_dir(self) -> Path:
        return self.root / "raw"

    @property
    def normalized_dir(self) -> Path:
        return self.root / "normalized"

    @property
    def traces_dir(self) -> Path:
        return self.root / "traces"

    @property
    def overlays_dir(self) -> Path:
        return self.root / "overlays"

    @property
    def audits_dir(self) -> Path:
        return self.root / "audits"

    def ensure(self) -> None:
        for directory in (self.artifacts_dir, self.raw_dir, self.normalized_dir, self.traces_dir, self.overlays_dir, self.audits_dir):
            directory.mkdir(parents=True, exist_ok=True)

    def resolve(self, kind: ArtifactKind) -> Path:
        mapping = {
            "raw": self.raw_dir,
            "normalized": self.normalized_dir,
            "traces": self.traces_dir,
            "overlays": self.overlays_dir,
            "audits": self.audits_dir,
        }
        return mapping[kind]
