from __future__ import annotations

import uuid
from uuid import UUID
from backend.models.entities import Document, Block
from backend.semantic.models.evidence import EvidenceSpan, EvidenceDocument

# Deterministic namespace for evidence spans
EVIDENCE_NAMESPACE = uuid.UUID("1a2b3c4d-5e6f-7a8b-9c0d-1e2f3a4b5c6d")

class EvidenceBuilder:
    """
    Deterministically maps parsed PDF Block structures to the canonical Evidence Layer.
    Preserves exact geometry, reading order placement, and styling metadata.
    """

    @classmethod
    def build_evidence_document(cls, document: Document) -> EvidenceDocument:
        """
        Builds the EvidenceDocument container from a parsed Document.
        """
        evidence_spans: list[EvidenceSpan] = []
        
        # Build index lookup for reading order index
        reading_order_map: dict[str, int] = {}
        for node in document.reading_order_nodes:
            reading_order_map[node.block_id] = node.order_index
            
        for page in document.pages:
            for idx, block in enumerate(page.blocks):
                # Detemine reading order index (fallback to spatial index if missing)
                reading_idx = reading_order_map.get(block.block_id, idx)
                
                # Deterministic stable UUID for the span
                span_uuid = uuid.uuid5(
                    EVIDENCE_NAMESPACE, 
                    f"{document.document_id}:{page.page_index}:{idx}:{block.block_id}"
                )
                
                # Gather font/styling information from child spans/lines if available
                fonts = set()
                font_sizes = []
                for line in block.lines:
                    for s in line.spans:
                        if s.font_name:
                            fonts.add(s.font_name)
                        if s.font_size:
                            font_sizes.append(s.font_size)
                            
                avg_font_size = sum(font_sizes) / len(font_sizes) if font_sizes else None
                primary_font = list(fonts)[0] if fonts else None
                
                provenance_data = {
                    "original_block_id": block.block_id,
                    "pymupdf_block_index": block.pymupdf_block_index,
                    "font_name": primary_font,
                    "font_size": avg_font_size,
                    "raw_bbox": {
                        "x0": block.raw_bbox.x0,
                        "y0": block.raw_bbox.y0,
                        "x1": block.raw_bbox.x1,
                        "y1": block.raw_bbox.y1,
                    } if block.raw_bbox else None,
                    "line_count": len(block.lines)
                }
                
                # Projection mapping block -> EvidenceSpan
                span = EvidenceSpan(
                    id=span_uuid,
                    page=page.page_index,
                    bbox=block.normalized_bbox or block.bbox,
                    text=block.text,
                    reading_order_index=reading_idx,
                    extraction_source="pymupdf",
                    extraction_confidence=1.0,
                    provenance=provenance_data
                )
                
                evidence_spans.append(span)
                
        return EvidenceDocument(
            document_id=document.document_id,
            spans=evidence_spans,
            metadata={
                "page_count": len(document.pages),
                "total_blocks": len(evidence_spans),
                "parser_version": document.parser_version
            }
        )
