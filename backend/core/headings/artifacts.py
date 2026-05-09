from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from backend.models import Document
from backend.storage.artifacts import ArtifactStore
from backend.utils.json import to_jsonable


def save_headings_artifact(store: ArtifactStore, document: Document) -> Path:
    payload = {
        "metadata": _build_metadata(document),
        "document": document.model_dump(mode="json"),
    }
    return store.save_json("normalized", f"{document.document_id}_stage5_headings", payload)


def _build_metadata(document: Document) -> dict[str, Any]:
    headings = document.metadata.get("headings", {}) if document.metadata else {}
    return {
        "document_id": document.document_id,
        "parser_version": document.parser_version,
        "saved_at": datetime.now(timezone.utc).isoformat(),
        "candidate_count": len(document.candidate_headings),
        "trace_id": headings.get("trace_id"),
        "headings": to_jsonable(headings),
    }