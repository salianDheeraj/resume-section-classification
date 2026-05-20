from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Any
from backend.models import SectionType, CandidateHeading

@dataclass(slots=True)
class SectionCandidate:
    candidate_id: str
    heading_candidate_id: str | None
    title: str
    section_type: SectionType
    confidence: float
    region_ids: list[str]
    start_region_index: int
    end_region_index: int
    reason_codes: list[str] = field(default_factory=list)
    ambiguity_markers: list[str] = field(default_factory=list)

class SectionCandidateResolver:
    def resolve(self, candidates: list[SectionCandidate]) -> list[SectionCandidate]:
        """Resolves overlapping or competing section candidates.
        
        Ranks deterministically by:
        1. Confidence descending.
        2. Exact lexical matches first.
        3. Size of region coverage descending.
        4. Start region index ascending (earlier in document).
        """
        if not candidates:
            return []

        # Detangle overlapping spans. If there are overlapping spans, we keep the higher ranked.
        sorted_candidates = sorted(
            candidates,
            key=lambda c: (
                -c.confidence,
                -1 if "EXACT_MATCH" in c.reason_codes else 0,
                -len(c.region_ids),
                c.start_region_index
            )
        )

        resolved: list[SectionCandidate] = []
        covered_indices: set[int] = set()

        for cand in sorted_candidates:
            # Check if this candidate overlaps significantly with already accepted candidate indices
            cand_indices = set(range(cand.start_region_index, cand.end_region_index))
            overlap = cand_indices.intersection(covered_indices)
            
            if not overlap:
                # No overlap, accept candidate
                resolved.append(cand)
                covered_indices.update(cand_indices)
            else:
                # If there's an overlap, check if we want to mark it as ambiguous/split
                cand.ambiguity_markers.append("OVERLAPPED_SPAN_REJECTED")
                # We do not append the overlapped candidate to the resolved list to prevent overlap.
                
        # Re-sort resolved candidates by start region index to restore document reading order
        resolved.sort(key=lambda c: c.start_region_index)
        return resolved
