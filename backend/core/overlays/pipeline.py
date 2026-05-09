from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

from backend.core.debugging.geometry import DocumentBundle, build_geometry_debug_payload
from backend.core.overlays.base import OverlayBuilder
from backend.core.pipeline import PipelineContext
from backend.models import Document, ParseTrace
from backend.storage.artifacts import ArtifactStore


@dataclass(slots=True)
class OverlayGenerationStage(OverlayBuilder):
    store: ArtifactStore | None = None

    async def run(self, document: Document, context: PipelineContext) -> Document:
        if self.store is None:
            return document

        payload = build_geometry_debug_payload(DocumentBundle(grouped=document))
        self.store.save_overlay(f"{document.document_id}_stage7_overlays", payload)

        output = document.model_copy(deep=True)
        output.metadata = dict(output.metadata)
        output.metadata["overlays"] = {
            "created_at": datetime.now(timezone.utc).isoformat(),
            "overlay_count": sum(len(page.get("overlays", [])) for page in payload.get("pages", [])),
        }
        output.traces.append(
            ParseTrace(
                document_id=output.document_id,
                stage="overlays",
                event="overlays_generated",
                created_at=datetime.now(timezone.utc),
                details={"overlay_count": output.metadata["overlays"]["overlay_count"]},
            )
        )
        return output
