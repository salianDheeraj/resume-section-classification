from __future__ import annotations

from uuid import UUID
import re
from backend.semantic.models.fragment import SemanticFragment
from backend.semantic.models.entry import SemanticEntry
from backend.semantic.models.evidence import EvidenceSpan
from backend.semantic.reconstruction.continuation import CandidateEntryGroup

class FragmentExtractor:
    """
    Extracts sub-entry atomic SemanticFragments (bullets, metrics, techs) from entry spans.
    Enforces identity stability via content-derived hashing.
    """

    @classmethod
    def extract_fragments(
        cls,
        entries: list[SemanticEntry],
        groups: list[CandidateEntryGroup],
        spans: list[EvidenceSpan]
    ) -> list[SemanticFragment]:
        """
        Extracts fragments from entries and binds their IDs back to SemanticEntry.fragment_ids.
        """
        fragments: list[SemanticFragment] = []
        
        # Build span lookup map
        span_by_id = {span.id: span for span in spans}
        
        # Build entry group lookup map by anchor span ID
        group_by_anchor_id = {str(group.anchor_span_id): group for group in groups}

        for entry in entries:
            anchor_span_id_str = entry.provenance.get("anchor_span_id")
            if not anchor_span_id_str or anchor_span_id_str not in group_by_anchor_id:
                continue

            group = group_by_anchor_id[anchor_span_id_str]
            group_spans = [span_by_id[sid] for sid in group.span_ids if sid in span_by_id]

            entry_fragment_ids = []

            for span in group_spans:
                text = (span.text or "").strip()
                if not text:
                    continue

                # Determine fragment type
                # Default type is responsibility
                frag_type = "responsibility"
                
                # Heuristic 1: If text contains metrics (digits + %, $, years, etc.)
                if re.search(r"\b\d+(?:%|\+)?\b|\$\b\d+|\b(?:million|billion|thousand|percent)\b", text, re.IGNORECASE):
                    frag_type = "metric"
                # Heuristic 2: If text is a bullet
                elif text.startswith(("•", "-", "*", "→", "●")) or bool(re.match(r"^\d+\s", text)):
                    frag_type = "bullet"
                # Heuristic 3: If text contains strong achievement verbs at start
                elif re.match(r"^(?:led|managed|developed|delivered|optimized|designed|created|built|architected|restructured|spearheaded|improved|increased|saved)\b", text, re.IGNORECASE):
                    frag_type = "achievement"
                # Heuristic 4: If text is short and contains listing of technologies
                elif len(text) < 80 and ("react" in text.lower() or "python" in text.lower() or "aws" in text.lower() or "c++" in text.lower() or "java" in text.lower() or "sql" in text.lower()):
                    frag_type = "technology"

                # Generate stable content-derived UUID (Audit Safety Rail)
                stable_id = SemanticFragment.generate_stable_id(
                    fragment_type=frag_type,
                    text=text,
                    page_index=span.page
                )

                fragment = SemanticFragment(
                    id=stable_id,
                    fragment_type=frag_type,
                    text=text,
                    evidence_span_ids=[span.id],
                    confidence=0.9,
                    semantic_embedding_id=None
                )
                
                fragments.append(fragment)
                entry_fragment_ids.append(stable_id)

            # Bind fragment IDs back to SemanticEntry
            entry.fragment_ids = entry_fragment_ids

        return fragments
