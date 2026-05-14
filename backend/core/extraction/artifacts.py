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
    structure_json: Path | None = None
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


def save_extraction_structure_artifact(store: ArtifactStore, document: Document, extraction_index: dict[str, Any]) -> Path:
    payload = {
        "metadata": {
            "document_id": document.document_id,
            "parser_version": document.parser_version,
            "saved_at": datetime.now(timezone.utc).isoformat(),
            "page_count": document.page_count,
            "block_count": sum(len(page.get("blocks", [])) for page in extraction_index.get("pages", [])),
            "line_count": sum(len(block.get("lines", [])) for page in extraction_index.get("pages", []) for block in page.get("blocks", [])),
            "span_count": sum(
                len(line.get("spans", []))
                for page in extraction_index.get("pages", [])
                for block in page.get("blocks", [])
                for line in block.get("lines", [])
            ),
        },
        "structure_trace": _build_extraction_structure_trace(document, extraction_index),
    }
    return store.save_json("normalized", f"{document.document_id}_stage1_extraction_structure", payload)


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
    structure_json = save_extraction_structure_artifact(store, raw_document, extraction_index)
    return ExtractionArtifactBundle(
        stage1_raw_json=raw_json,
        stage2_normalized_json=normalized_json,
        trace_json=trace_json,
        structure_json=structure_json,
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


def _build_extraction_structure_trace(document: Document, extraction_index: dict[str, Any]) -> dict[str, Any]:
    pages: list[dict[str, Any]] = []
    giant_blocks: list[dict[str, Any]] = []

    for page_doc, page_index_entry in zip(document.pages, extraction_index.get("pages", [])):
        block_traces: list[dict[str, Any]] = []
        for block_doc, block_index_entry in zip(page_doc.blocks, page_index_entry.get("blocks", [])):
            line_count = block_index_entry.get("line_count", 0)
            span_count = block_index_entry.get("span_count", 0)
            text = block_index_entry.get("text", "") or block_doc.text or ""
            text_length = len(text)
            hybrid_block = bool(line_count > 1 or span_count > 3 or text_length > 220)
            block_trace = {
                "block_id": block_doc.block_id,
                "block_index": block_index_entry.get("block_index"),
                "block_type": block_index_entry.get("block_type"),
                "line_count": line_count,
                "span_count": span_count,
                "text_length": text_length,
                "line_texts": [line.get("text", "") for line in block_index_entry.get("lines", [])],
                "span_texts": [span.get("text", "") for line in block_index_entry.get("lines", []) for span in line.get("spans", [])],
                "hybrid_block": hybrid_block,
                "text_preview": text[:200],
            }
            block_traces.append(block_trace)
            if hybrid_block:
                giant_blocks.append({"page_index": page_doc.page_index, **block_trace})

        pages.append(
            {
                "page_index": page_doc.page_index,
                "block_count": len(page_index_entry.get("blocks", [])),
                "blocks": block_traces,
            }
        )

    return {
        "document_id": document.document_id,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "pages": pages,
        "hybrid_blocks": giant_blocks,
    }
