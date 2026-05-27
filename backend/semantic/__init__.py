"""
Entry-centric Intermediate Semantic Representation (ISR) package.
Decouples upstream intelligence from extraction geometry.
Exposes both legacy pipeline adapters and the modern modern Pydantic ISR models.
"""

from dataclasses import dataclass, field
from typing import Optional

from backend.models import BoundingBox

# Legacy Models for backward compatibility
@dataclass
class SemanticAnchor:
    """Minimal semantic anchor - heading position."""
    block_id: str
    page: int
    bbox: BoundingBox
    text: str = ""


@dataclass
class SemanticBlock:
    """Minimal semantic block - content element."""
    block_id: str
    text: str
    bbox: BoundingBox
    page: int
    block_type: str = "paragraph"  # paragraph, list_item, heading, etc
    metadata: dict = field(default_factory=dict)


@dataclass
class SemanticSection:
    """Minimal semantic section - grouping of blocks."""
    section_id: str
    label: str
    blocks: list[SemanticBlock] = field(default_factory=list)
    anchor: Optional[SemanticAnchor] = None
    metadata: dict = field(default_factory=dict)


@dataclass
class SemanticDocument:
    """Minimal semantic ISR - flat structure."""
    document_id: str
    pages: list = field(default_factory=list)
    sections: list[SemanticSection] = field(default_factory=list)
    metadata: dict = field(default_factory=dict)


def adapter_document_to_semantic(document) -> SemanticDocument:
    """Minimal adapter: convert parser Document to SemanticDocument using locality-bounded reconstruction."""
    from backend.core.semantic_reconstruction import build_semantic_document
    return build_semantic_document(document)


def semantic_document_to_json_file(semantic_doc: SemanticDocument, path: str) -> None:
    """Minimal serialization: save SemanticDocument to JSON."""
    import json
    data = {
        "document_id": semantic_doc.document_id,
        "pages": semantic_doc.pages,
        "sections": [
            {
                "section_id": s.section_id,
                "label": s.label,
                "blocks": [
                    {
                        "block_id": b.block_id,
                        "text": b.text,
                        "page": b.page,
                        "block_type": b.block_type,
                        "bbox": {
                            "x0": b.bbox.x0,
                            "y0": b.bbox.y0,
                            "x1": b.bbox.x1,
                            "y1": b.bbox.y1,
                        }
                    }
                    for b in s.blocks
                ],
                "anchor": {
                    "block_id": s.anchor.block_id,
                    "page": s.anchor.page,
                    "text": s.anchor.text,
                    "bbox": {
                        "x0": s.anchor.bbox.x0,
                        "y0": s.anchor.bbox.y0,
                        "x1": s.anchor.bbox.x1,
                        "y1": s.anchor.bbox.y1,
                    }
                } if s.anchor else None,
                "metadata": s.metadata,
            }
            for s in semantic_doc.sections
        ],
        "metadata": semantic_doc.metadata,
    }
    with open(path, "w") as f:
        json.dump(data, f, indent=2)


# New Canonical Pydantic Semantic ISR Models
from backend.semantic.models.evidence import EvidenceSpan, EvidenceDocument
from backend.semantic.models.fragment import SemanticFragment
from backend.semantic.models.entry import SemanticEntry
from backend.semantic.models.section import SemanticSection as NewSemanticSection
from backend.semantic.models.suggestion import Suggestion
from backend.semantic.models.provenance import Provenance
from backend.semantic.models.isr import ResumeISR

__all__ = [
    "SemanticDocument",
    "SemanticSection",
    "SemanticBlock",
    "SemanticAnchor",
    "adapter_document_to_semantic",
    "semantic_document_to_json_file",
    
    "EvidenceSpan",
    "EvidenceDocument",
    "SemanticFragment",
    "SemanticEntry",
    "NewSemanticSection",
    "Suggestion",
    "Provenance",
    "ResumeISR",
]
