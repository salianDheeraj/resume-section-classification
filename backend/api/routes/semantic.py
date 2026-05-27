from __future__ import annotations

import json
import logging
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from backend.core.config import Settings, get_settings
from backend.storage.layout import StorageLayout
from backend.models import Document
from backend.semantic.builders.isr_builder import ISRBuilder
from backend.semantic.models.isr import ResumeISR
from backend.semantic.models.entry import SemanticEntry
from backend.semantic.models.fragment import SemanticFragment

LOGGER = logging.getLogger(__name__)

router = APIRouter(prefix="/api/semantic", tags=["semantic"])

def _load_document(document_id: str, settings: Settings) -> Document:
    """Helper to locate and parse normalized Document from storage layout."""
    layout = StorageLayout(root=settings.storage_root)
    artifacts = layout.normalized_dir

    doc_artifact = None
    for artifact_file in artifacts.glob(f"*{document_id}*.json"):
        try:
            content = artifact_file.read_text(encoding="utf-8")
            data = json.loads(content)
            if data.get("document_id") == document_id:
                doc_artifact = data
                break
        except Exception:
            pass

    if not doc_artifact:
        raise HTTPException(status_code=404, detail=f"Normalized document not found: {document_id}")

    try:
        return Document.model_validate(doc_artifact)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to validate document artifact: {str(e)}")


@router.get("/{document_id}", response_model=ResumeISR)
async def get_full_isr(
    document_id: str,
    settings: Settings = Depends(get_settings)
) -> ResumeISR:
    """
    Returns the complete entry-centric Intermediate Semantic Representation (ISR) for a document.
    """
    doc = _load_document(document_id, settings)
    try:
        return ISRBuilder.build_isr(doc)
    except Exception as e:
        LOGGER.error(f"Failed to build Semantic ISR: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"ISR Reconstruction failed: {str(e)}")


@router.get("/{document_id}/entries", response_model=list[SemanticEntry])
async def get_isr_entries(
    document_id: str,
    settings: Settings = Depends(get_settings)
) -> list[SemanticEntry]:
    """
    Returns only the reconstructed SemanticEntries of a document.
    """
    doc = _load_document(document_id, settings)
    try:
        isr = ISRBuilder.build_isr(doc)
        return isr.entries
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to extract semantic entries: {str(e)}")


@router.get("/{document_id}/fragments/{fragment_id}", response_model=SemanticFragment)
async def get_isr_fragment(
    document_id: str,
    fragment_id: UUID,
    settings: Settings = Depends(get_settings)
) -> SemanticFragment:
    """
    Returns a specific SemanticFragment with any attached suggestions.
    """
    doc = _load_document(document_id, settings)
    try:
        isr = ISRBuilder.build_isr(doc)
        for fragment in isr.fragments:
            if fragment.id == fragment_id:
                return fragment
        raise HTTPException(status_code=404, detail=f"SemanticFragment not found: {fragment_id}")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch fragment: {str(e)}")
