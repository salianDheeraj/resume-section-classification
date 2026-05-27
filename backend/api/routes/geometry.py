from __future__ import annotations

import json
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query

from backend.core.config import Settings, get_settings
from backend.core.debugging.geometry import DocumentBundle, build_geometry_debug_payload
from backend.models import Document
from backend.storage.layout import StorageLayout


router = APIRouter(prefix="/api/debug", tags=["geometry"])


@router.get("/geometry/{document_id}")
async def geometry_debug(
    document_id: str,
    zoom: float = Query(1.0, gt=0.0),
    compare_to: list[str] | None = Query(default=None),
    settings: Settings = Depends(get_settings),
) -> dict[str, object]:
    layout = StorageLayout(root=settings.storage_root)
    bundle = _load_bundle(layout, document_id)
    if bundle.raw is None and bundle.normalized is None and bundle.ordered is None and bundle.grouped is None:
        raise HTTPException(status_code=404, detail=f"Geometry not found for document: {document_id}")

    compare_bundles = [_load_bundle(layout, other_id) for other_id in (compare_to or [])]
    return build_geometry_debug_payload(bundle, zoom=zoom, compare_bundles=compare_bundles)


def _load_bundle(layout: StorageLayout, document_id: str) -> DocumentBundle:
    raw_doc = _load_document_artifact(layout, document_id, kind="raw", stage_suffix="stage1_raw")
    normalized_doc = _load_document_artifact(layout, document_id, kind="normalized", stage_suffix="stage2_normalized")
    ordered_doc = _load_document_artifact(layout, document_id, kind="normalized", stage_suffix="stage3_ordered")

    # Load from the new OverlayProjectionStage snapshot first
    grouped_doc = _load_document_artifact(layout, document_id, kind="normalized", stage_suffix="stage6_projection")
    if not grouped_doc:
        grouped_doc = _load_document_artifact(layout, document_id, kind="normalized", stage_suffix="final")
    
    # Fallback to legacy outputs only if the new projection stage is not found
    if not grouped_doc:
        sections_doc = _load_document_artifact(layout, document_id, kind="normalized", stage_suffix="stage6_sections")
        ownership_doc = _load_document_artifact(layout, document_id, kind="normalized", stage_suffix="stage6_ownership")
        grouped_doc = sections_doc or ownership_doc or _load_document_artifact(layout, document_id, kind="normalized", stage_suffix="stage5_headings") or _load_document_artifact(layout, document_id, kind="normalized", stage_suffix="stage4_regions")

        # merge ownership metadata into grouped document when both exist so overlays can access assignments
        if grouped_doc and ownership_doc and ownership_doc.metadata:
            grouped_meta = dict(grouped_doc.metadata or {})
            grouped_meta["ownership"] = ownership_doc.metadata.get("ownership") or ownership_doc.metadata.get("ownership_index")
            grouped_doc.metadata = grouped_meta

    return DocumentBundle(raw=raw_doc, normalized=normalized_doc, ordered=ordered_doc, grouped=grouped_doc)


def _load_document_artifact(layout: StorageLayout, document_id: str, *, kind: str, stage_suffix: str) -> Document | None:
    kind_dir = layout.resolve(kind)  # type: ignore[arg-type]
    exact_path = kind_dir / f"{document_id}_{stage_suffix}.json"
    if exact_path.exists():
        return _parse_document_artifact(exact_path)

    candidates = sorted(kind_dir.glob(f"{document_id}*{stage_suffix}.json"))
    if not candidates:
        candidates = sorted(kind_dir.glob(f"*{document_id}*{stage_suffix}.json"))
    if not candidates:
        return None
    return _parse_document_artifact(candidates[-1])


def _parse_document_artifact(path: Path) -> Document:
    data = json.loads(path.read_text(encoding="utf-8"))
    document_data = data.get("document", data)
    return Document.model_validate(document_data)
