from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from backend.models import Document
from backend.storage.artifacts import ArtifactStore
from backend.utils.json import to_jsonable


def save_ordered_artifact(store: ArtifactStore, document: Document) -> Path:
    payload = {
        "metadata": _build_metadata(document),
        "document": document.model_dump(mode="json"),
    }
    return store.save_json("normalized", f"{document.document_id}_stage3_ordered", payload)


def _build_metadata(document: Document) -> dict[str, Any]:
    reading_graph = document.metadata.get("reading_graph", {}) if document.metadata else {}
    return {
        "document_id": document.document_id,
        "parser_version": document.parser_version,
        "saved_at": datetime.now(timezone.utc).isoformat(),
        "page_count": document.page_count,
        "node_count": len(document.reading_order_nodes),
        "trace_id": reading_graph.get("trace_id"),
        "reading_graph": to_jsonable(reading_graph),
    }
