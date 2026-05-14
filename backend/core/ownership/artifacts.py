from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from backend.models import Document
from backend.storage.artifacts import ArtifactStore
from backend.utils.json import to_jsonable


def save_stage6_ownership_artifact(store: ArtifactStore, document: Document, ownership_index: dict[str, Any]) -> Path:
    # embed ownership index inside the document metadata so _load_document_artifact
    # returns a Document with ownership assignments accessible at
    # document.metadata["ownership"]["assignments"]
    doc_json = document.model_dump(mode="json")
    doc_meta = dict(doc_json.get("metadata") or {})
    doc_meta["ownership"] = to_jsonable(ownership_index)
    doc_json["metadata"] = doc_meta

    payload = {
        "metadata": {
            "document_id": document.document_id,
            "parser_version": document.parser_version,
            "stage": "stage6_ownership",
            "created_at": document.created_at.isoformat(),
        },
        "document": doc_json,
    }
    return store.save_json("normalized", f"{document.document_id}_stage6_ownership", payload)


def save_stage6_ownership_transitions_artifact(store: ArtifactStore, document: Document, ownership_index: dict[str, Any]) -> Path:
    payload = {
        "metadata": {
            "document_id": document.document_id,
            "parser_version": document.parser_version,
            "stage": "stage6_ownership_transitions",
            "created_at": document.created_at.isoformat(),
            "transition_count": len(ownership_index.get("transitions", [])),
            "anchor_count": len(ownership_index.get("anchors", [])),
        },
        "document": document.model_dump(mode="json"),
        "ownership_trace": to_jsonable({
            "anchors": ownership_index.get("anchors", []),
            "transitions": ownership_index.get("transitions", []),
        }),
    }
    return store.save_json("normalized", f"{document.document_id}_stage6_ownership_transitions", payload)
