from __future__ import annotations

from uuid import UUID
import logging
from backend.semantic.models.entry import SemanticEntry
from backend.semantic.models.evidence import EvidenceSpan
from backend.semantic.reconstruction.continuation import CandidateEntryGroup

LOGGER = logging.getLogger(__name__)

class EntryReconstructor:
    """
    Promotes CandidateEntryGroups into canonical SemanticEntry structures.
    Applies identity stabilization hashes and calculates composite scoring indicators.
    """

    @classmethod
    def reconstruct_entries(
        cls,
        groups: list[CandidateEntryGroup],
        spans: list[EvidenceSpan],
        roles_by_span_id: dict[UUID, list[any]] = None
    ) -> list[SemanticEntry]:
        """
        Transforms continuation groups to SemanticEntries with content-derived stable IDs.
        """
        entries: list[SemanticEntry] = []
        roles_by_span_id = roles_by_span_id or {}
        span_by_id = {span.id: span for span in spans}

        for group in groups:
            # 1. Collect roles present in this continuation group
            org_roles = []
            title_roles = []
            date_roles = []
            loc_roles = []

            group_spans = [span_by_id[sid] for sid in group.span_ids if sid in span_by_id]
            if not group_spans:
                continue

            for span in group_spans:
                roles = roles_by_span_id.get(span.id, [])
                for role in roles:
                    role_type_str = str(getattr(role, "role_type", ""))
                    if "ORGANIZATION" in role_type_str:
                        org_roles.append(role)
                    elif "ROLE_TITLE" in role_type_str:
                        title_roles.append(role)
                    elif "DATE_RANGE" in role_type_str:
                        date_roles.append(role)
                    elif "LOCATION" in role_type_str:
                        loc_roles.append(role)

            # 2. Extract representative strings for title, org, date, location
            title_text = title_roles[0].text if title_roles else None
            org_text = org_roles[0].text if org_roles else None
            date_text = date_roles[0].text if date_roles else None
            loc_text = loc_roles[0].text if loc_roles else None

            # 3. Determine entry type (fallback to experience)
            entry_type = "experience"
            # If we find education keywords or roles, we label as education
            for span in group_spans:
                txt = span.text.lower()
                if "education" in txt or "university" in txt or "college" in txt or "degree" in txt or "gpa" in txt:
                    entry_type = "education"
                    break

            # 4. Generate STABLE, content-derived ID for identity stability (Audit Safety Rail)
            stable_id = SemanticEntry.generate_stable_id(
                entry_type=entry_type,
                title=title_text,
                organization=org_text,
                page_index=group.page_index
            )

            # 5. Composite Heuristic Scoring
            # Calculate boundary and coherence metrics
            has_title = 1.0 if title_roles else 0.0
            has_org = 1.0 if org_roles else 0.0
            has_date = 1.0 if date_roles else 0.0
            
            coherence = (has_title + has_org + has_date) / 3.0
            overall_confidence = max(0.5, group.running_confidence)

            # Build section candidate list (coarse prediction)
            section_candidates = []
            if entry_type == "education":
                section_candidates.append({"label": "Education", "confidence": 0.9})
            else:
                section_candidates.append({"label": "Experience", "confidence": 0.85})

            entry = SemanticEntry(
                id=stable_id,
                entry_type=entry_type,
                title=title_text,
                organization=org_text,
                date_range=date_text,
                location=loc_text,
                fragment_ids=[],  # Filled during fragment extraction
                section_candidates=section_candidates,
                confidence=overall_confidence,
                provenance={
                    "anchor_span_id": str(group.anchor_span_id),
                    "coherence_score": coherence,
                    "span_count": len(group_spans),
                    "page_index": group.page_index
                }
            )
            entries.append(entry)

        return entries
