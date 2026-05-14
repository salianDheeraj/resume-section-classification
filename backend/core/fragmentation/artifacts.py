from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from backend.models import Document
from backend.storage.artifacts import ArtifactStore

from .models import FragmentationStageReport, model_to_jsonable


def save_stage2_fragmentation_artifact(
    store: ArtifactStore,
    *,
    document: Document,
    report: FragmentationStageReport,
) -> Path:
    payload: dict[str, Any] = {
        "metadata": {
            "document_id": document.document_id,
            "parser_version": document.parser_version,
            "saved_at": datetime.now(timezone.utc).isoformat(),
            "source_path": str(document.source_path),
            "page_count": document.page_count,
            "source_block_count": report.source_block_count,
            "fragment_count": report.fragment_count,
            "split_count": report.split_count,
            "stage": "stage2_fragmentation",
        },
        "fragmentation": model_to_jsonable(report),
        "document": document.model_dump(mode="json"),
    }
    return store.save_json("normalized", f"{document.document_id}_stage2_fragmentation", payload)
