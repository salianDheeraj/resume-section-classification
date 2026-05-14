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


def save_root_anchors_artifact(store: ArtifactStore, document: Document, root_anchor_trace: dict[str, Any]) -> Path:
    payload = {
        "metadata": {
            "document_id": document.document_id,
            "parser_version": document.parser_version,
            "saved_at": datetime.now(timezone.utc).isoformat(),
            "promoted_root_anchor_count": len(root_anchor_trace.get("promoted_root_anchors", [])),
            "filtered_heading_count": len(root_anchor_trace.get("filtered_headings", [])),
        },
        "document": document.model_dump(mode="json"),
        "root_anchor_trace": to_jsonable(root_anchor_trace),
    }
    return store.save_json("normalized", f"{document.document_id}_stage5_root_anchors", payload)


def save_heading_ingress_artifact(store: ArtifactStore, document: Document, heading_ingress: dict[str, Any]) -> Path:
    payload = {
        "metadata": {
            "document_id": document.document_id,
            "parser_version": document.parser_version,
            "saved_at": datetime.now(timezone.utc).isoformat(),
            "page_count": len(heading_ingress.get("pages", [])),
            "block_count": heading_ingress.get("block_count", 0),
        },
        "document": document.model_dump(mode="json"),
        "heading_ingress": to_jsonable(heading_ingress),
    }
    return store.save_json("normalized", f"{document.document_id}_stage5_heading_ingress", payload)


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