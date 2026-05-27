from __future__ import annotations

import uuid
from backend.models.entities import Document
from backend.semantic.models.isr import ResumeISR
from backend.semantic.builders.evidence_builder import EvidenceBuilder
from backend.semantic.reconstruction.continuation import ContinuationReconstructor
from backend.semantic.reconstruction.entry_reconstructor import EntryReconstructor
from backend.semantic.reconstruction.section_inference import SectionInferenceEngine
from backend.semantic.reconstruction.fragment_extractor import FragmentExtractor
from backend.semantic.builders.provenance_tracker import ProvenanceTracker
from backend.core.entries.roles import assemble_role_candidates

class ISRBuilder:
    """
    Central pipeline orchestrator that processes legacy parsed Document objects
    and produces the canonical, decoupled ResumeISR semantic object.
    """

    @classmethod
    def build_isr(cls, document: Document) -> ResumeISR:
        """
        Runs the end-to-end Entry-Centric Semantic Reconstruction pipeline.
        """
        # 1. Map Blocks to EvidenceSpans
        evidence_doc = EvidenceBuilder.build_evidence_document(document)
        spans = evidence_doc.spans

        # 2. Collect roles for spans by mapping block_id back
        # First gather role candidates using deterministic role detectors
        # Gather flat blocks list from document
        flat_blocks = []
        for page in document.pages:
            flat_blocks.extend(page.blocks)

        role_candidates = assemble_role_candidates(flat_blocks)
        
        # Build span_id mappings
        # Map span UUIDs to matching block role candidates
        block_id_to_span_id = {}
        for span in spans:
            original_block_id = span.provenance.get("original_block_id")
            if original_block_id:
                block_id_to_span_id[original_block_id] = span.id

        roles_by_span_id = {}
        for role in role_candidates:
            span_id = block_id_to_span_id.get(role.block_id)
            if span_id:
                if span_id not in roles_by_span_id:
                    roles_by_span_id[span_id] = []
                roles_by_span_id[span_id].append(role)

        # 3. Continuation Engine grouping (with column-aware projection safety)
        groups = ContinuationReconstructor.reconstruct_groups(spans, roles_by_span_id)

        # 4. Entry Reconstructor (stable ID generation + boundary promotion)
        entries = EntryReconstructor.reconstruct_entries(groups, spans, roles_by_span_id)

        # 5. Semantic Section Inference (probabilistic clustering)
        sections = SectionInferenceEngine.infer_sections(entries, document.candidate_headings)

        # 6. Fragment Extraction (clause/bullet parsing + ID anchoring)
        fragments = FragmentExtractor.extract_fragments(entries, groups, spans)

        # 7. Traceability Provenance attachment
        ProvenanceTracker.attach_provenance(entries, fragments, sections, document.parser_version)

        # 8. Assemble ResumeISR
        isr_uuid = uuid.uuid5(uuid.NAMESPACE_DNS, f"isr:{document.document_id}")

        return ResumeISR(
            id=isr_uuid,
            document_id=document.document_id,
            sections=sections,
            entries=entries,
            fragments=fragments,
            evidence_spans=spans,
            suggestions=[],  # Empty for base reconstruction
            provenance={
                "parser_version": document.parser_version,
                "reconstruction_engine": "entry_centric_isr_v2",
                "evidence_span_count": len(spans),
                "reconstructed_entries": len(entries)
            },
            metadata={
                "fingerprint": document.fingerprint,
                "created_at": str(document.created_at)
            }
        )
