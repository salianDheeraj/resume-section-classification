from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from backend.models import Document
from backend.storage.artifacts import ArtifactStore
from backend.utils.json import to_jsonable


def save_sections_artifact(store: ArtifactStore, document: Document) -> Path:
    payload = {
        "metadata": _build_metadata(document),
        "document": document.model_dump(mode="json"),
    }
    return store.save_json("normalized", f"{document.document_id}_stage6_sections", payload)


def _build_metadata(document: Document) -> dict[str, Any]:
    sections = document.metadata.get("sections", {}) if document.metadata else {}
    return {
        "document_id": document.document_id,
        "parser_version": document.parser_version,
        "saved_at": datetime.now(timezone.utc).isoformat(),
        "section_count": len(document.sections),
        "trace_id": sections.get("trace_id"),
        "sections": to_jsonable(sections),
    }