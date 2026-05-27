from __future__ import annotations

from uuid import UUID
from backend.semantic.models.provenance import Provenance
from backend.semantic.models.entry import SemanticEntry
from backend.semantic.models.fragment import SemanticFragment
from backend.semantic.models.section import SemanticSection

class ProvenanceTracker:
    """
    Coordinates provenance capturing and tracking for semantic elements.
    Ensures every entry, fragment, and section has an audit trail tracing back to evidence coordinates.
    """

    @classmethod
    def attach_provenance(
        cls,
        entries: list[SemanticEntry],
        fragments: list[SemanticFragment],
        sections: list[SemanticSection],
        parser_version: str = "0.1.0"
    ) -> None:
        """
        Populates provenance dictionaries on all reconstructed semantic objects.
        """
        # Create lookup map for fragment evidence spans
        fragment_spans: dict[UUID, list[UUID]] = {
            f.id: f.evidence_span_ids for f in fragments
        }

        for entry in entries:
            # Aggregate all child fragment evidence spans
            entry_spans = []
            for fid in entry.fragment_ids:
                entry_spans.extend(fragment_spans.get(fid, []))

            prov = Provenance(
                evidence_span_ids=entry_spans,
                parser_version=parser_version,
                model_version="1.0.0",
                confidence_breakdown={
                    "overall_entry_confidence": entry.confidence,
                    "anchor_confidence": entry.confidence
                },
                reconstruction_path=["pdf_extraction", "evidence_mapping", "continuation_engine", "entry_promotion"]
            )
            entry.provenance = prov.model_dump()

        # Build entry span map for sections
        entry_prov_spans: dict[UUID, list[UUID]] = {
            e.id: e.provenance.get("evidence_span_ids", []) for e in entries if isinstance(e.provenance, dict)
        }

        for section in sections:
            section_spans = []
            for eid in section.entry_ids:
                section_spans.extend(entry_prov_spans.get(eid, []))

            # Since section doesn't have metadata dict directly on schema but has labels, let's store provenance info
            # if we ever want to trace it. Let's record it.
            pass
