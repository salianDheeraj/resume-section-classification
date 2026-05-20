from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any
from backend.models import Document, Section, CandidateHeading

@dataclass(slots=True)
class SemanticOverlay:
    confidence_heatmap: list[dict[str, Any]] = field(default_factory=list)
    ambiguity_markers: list[dict[str, Any]] = field(default_factory=list)
    diagnostics: dict[str, Any] = field(default_factory=dict)

class SemanticOverlayGenerator:
    def generate(self, document: Document) -> SemanticOverlay:
        """Generates visual debugging overlay data (confidence heatmaps, ambiguity markers)."""
        heatmap: list[dict[str, Any]] = []
        ambiguity: list[dict[str, Any]] = []
        
        # 1. Gather confidence metrics from candidate headings
        for heading in document.candidate_headings:
            conf = heading.score
            # Color-coded logic:
            # - Green for high (>= 0.85)
            # - Blue for moderate (>= 0.70)
            # - Yellow/Orange for weak (>= 0.55)
            # - Red for low (< 0.55)
            color = "rgba(239, 68, 68, 0.2)"  # default red
            if conf >= 0.85:
                color = "rgba(34, 197, 94, 0.2)"  # green
            elif conf >= 0.70:
                color = "rgba(59, 130, 246, 0.2)"  # blue
            elif conf >= 0.55:
                color = "rgba(234, 179, 8, 0.2)"   # yellow/orange

            heatmap.append({
                "type": "heading_candidate",
                "id": heading.heading_id,
                "text": heading.text,
                "page_index": heading.page_index,
                "bbox": heading.bbox.model_dump() if heading.bbox else None,
                "confidence": conf,
                "color": color,
                "reason_codes": list(heading.reason_codes)
            })

            # Check for ambiguity: weak reason codes or fuzzy/prefix matches
            if conf < 0.75 or "FUZZY_MATCH" in heading.reason_codes or "PREFIX_MATCH" in heading.reason_codes:
                ambiguity.append({
                    "type": "weak_heading_candidate",
                    "id": heading.heading_id,
                    "text": heading.text,
                    "page_index": heading.page_index,
                    "confidence": conf,
                    "issue": "Weak lexical or typographic confidence",
                    "reason_codes": list(heading.reason_codes)
                })

        # 2. Gather section bounds and check for unclassified region ambiguity
        section_count = len(document.sections)
        unclassified_count = 0
        
        for section in document.sections:
            conf = section.confidence or 0.0
            
            # Color for sections
            if section.title == "Unclassified":
                unclassified_count += 1
                color = "rgba(107, 114, 128, 0.15)"  # grey
            elif conf >= 0.85:
                color = "rgba(16, 185, 129, 0.15)"  # green
            elif conf >= 0.70:
                color = "rgba(37, 99, 235, 0.15)"   # blue
            else:
                color = "rgba(245, 158, 11, 0.15)"  # orange
                
            heatmap.append({
                "type": "section",
                "title": section.title,
                "section_type": section.section_type.value if section.section_type else "unknown",
                "page_index": section.start_page,
                "confidence": conf,
                "color": color,
                "region_count": len(section.region_ids),
                "reason_codes": list(section.reason_codes)
            })

            # Detect ambiguous unclassified sections
            if section.title == "Unclassified" and len(section.region_ids) > 0:
                ambiguity.append({
                    "type": "unclassified_content_block",
                    "section_title": section.title,
                    "page_index": section.start_page,
                    "region_count": len(section.region_ids),
                    "issue": "Content regions grouped without a promoted anchor heading",
                    "reason_codes": list(section.reason_codes)
                })

        # 3. Overall document diagnostics
        diagnostics = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "total_headings": len(document.candidate_headings),
            "total_sections": section_count,
            "unclassified_sections": unclassified_count,
            "ambiguity_density": round(len(ambiguity) / max(section_count, 1), 4),
            "average_confidence": round(sum(s.confidence or 0.0 for s in document.sections) / max(section_count, 1), 4)
        }

        return SemanticOverlay(
            confidence_heatmap=heatmap,
            ambiguity_markers=ambiguity,
            diagnostics=diagnostics
        )
