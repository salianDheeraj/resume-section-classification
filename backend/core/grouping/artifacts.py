from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from backend.models import Document
from backend.storage.artifacts import ArtifactStore
from backend.utils.json import to_jsonable


def save_regions_artifact(store: ArtifactStore, document: Document) -> Path:
    payload = {
        "metadata": _build_metadata(document),
        "document": document.model_dump(mode="json"),
    }
    return store.save_json("normalized", f"{document.document_id}_stage4_regions", payload)


def save_section_local_grouping_artifact(store: ArtifactStore, document: Document) -> Path:
    payload = {
        "metadata": _build_section_local_grouping_metadata(document),
        "document": document.model_dump(mode="json"),
    }
    return store.save_json("normalized", f"{document.document_id}_stage7_section_local_grouping", payload)


def _build_metadata(document: Document) -> dict[str, Any]:
    region_debug = document.metadata.get("regions", {}) if document.metadata else {}
    return {
        "document_id": document.document_id,
        "parser_version": document.parser_version,
        "saved_at": datetime.now(timezone.utc).isoformat(),
        "region_count": len(document.regions),
        "unknown_region_count": len(document.unknown_regions),
        "trace_id": region_debug.get("trace_id"),
        "region_debug": to_jsonable(region_debug),
    }


def _build_section_local_grouping_metadata(document: Document) -> dict[str, Any]:
    grouping = document.metadata.get("section_local_grouping", {}) if document.metadata else {}
    return {
        "document_id": document.document_id,
        "parser_version": document.parser_version,
        "saved_at": datetime.now(timezone.utc).isoformat(),
        "section_count": len(document.sections),
        "trace_id": grouping.get("trace_id"),
        "section_local_grouping": to_jsonable(grouping),
    }
