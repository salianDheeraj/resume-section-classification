from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from backend.models import Document, ParseTrace
from backend.storage.artifacts import ArtifactStore
from backend.utils.json import to_jsonable


@dataclass(slots=True)
class ExtractionArtifactBundle:
    stage1_raw_json: Path | None = None
    stage2_normalized_json: Path | None = None
    trace_json: Path | None = None
    page_images: list[Path] = field(default_factory=list)


def save_stage1_raw_artifact(store: ArtifactStore, document: Document, extraction_index: dict[str, Any]) -> Path:
    payload = _build_artifact_payload(
        document=document,
        stage="stage1_raw",
        extraction_index=extraction_index,
    )
    return store.save_json("raw", f"{document.document_id}_stage1_raw", payload)


def save_stage2_normalized_artifact(store: ArtifactStore, document: Document, extraction_index: dict[str, Any]) -> Path:
    payload = _build_artifact_payload(
        document=document,
        stage="stage2_normalized",
        extraction_index=extraction_index,
    )
    return store.save_json("normalized", f"{document.document_id}_stage2_normalized", payload)


def save_trace_artifact(store: ArtifactStore, document: Document, traces: list[ParseTrace]) -> Path:
    payload = {
        "metadata": {
            "document_id": document.document_id,
            "parser_version": document.parser_version,
            "saved_at": datetime.now(timezone.utc).isoformat(),
            "trace_count": len(traces),
        },
        "traces": [trace.model_dump(mode="json") for trace in traces],
    }
    return store.save_json("traces", f"{document.document_id}_parse_trace", payload)


def save_extraction_artifacts(
    store: ArtifactStore,
    *,
    raw_document: Document,
    normalized_document: Document,
    extraction_index: dict[str, Any],
    traces: list[ParseTrace],
    page_images: list[Path] | None = None,
) -> ExtractionArtifactBundle:
    raw_json = save_stage1_raw_artifact(store, raw_document, extraction_index)
    normalized_json = save_stage2_normalized_artifact(store, normalized_document, extraction_index)
    trace_json = save_trace_artifact(store, raw_document, traces)
    return ExtractionArtifactBundle(
        stage1_raw_json=raw_json,
        stage2_normalized_json=normalized_json,
        trace_json=trace_json,
        page_images=list(page_images or []),
    )


def _build_artifact_payload(*, document: Document, stage: str, extraction_index: dict[str, Any]) -> dict[str, Any]:
    return {
        "metadata": {
            "document_id": document.document_id,
            "parser_version": document.parser_version,
            "created_at": document.created_at.isoformat(),
            "saved_at": datetime.now(timezone.utc).isoformat(),
            "source_path": str(document.source_path),
            "page_count": document.page_count,
            "stage": stage,
            "extraction_index": extraction_index,
            "document_metadata": to_jsonable(document.metadata),
        },
        "document": document.model_dump(mode="json"),
    }
