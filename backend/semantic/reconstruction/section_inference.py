from __future__ import annotations

import logging
from backend.semantic.models.entry import SemanticEntry
from backend.semantic.models.section import SemanticSection

LOGGER = logging.getLogger(__name__)

class SectionInferenceEngine:
    """
    Groups reconstructed entries into approximate, multi-candidate labeled Sections.
    Enforces identity stability via deterministic hashing on section headers.
    """

    @classmethod
    def infer_sections(
        cls, 
        entries: list[SemanticEntry], 
        candidate_headings: list[any] = None
    ) -> list[SemanticSection]:
        """
        Builds SemanticSection clusters by analyzing entry groupings and heading markers.
        """
        sections: list[SemanticSection] = []
        candidate_headings = candidate_headings or []

        # Group entries by their predicted section candidate labels
        # (experience entries go to Experience section, education to Education, etc.)
        experience_entries = []
        education_entries = []
        project_entries = []
        other_entries = []

        for entry in entries:
            # Check the first candidate label
            lbl = "Experience"
            if entry.section_candidates:
                lbl = entry.section_candidates[0].get("label", "Experience")

            if lbl == "Experience":
                experience_entries.append(entry.id)
            elif lbl == "Education":
                education_entries.append(entry.id)
            elif lbl == "Projects" or entry.entry_type == "project":
                project_entries.append(entry.id)
            else:
                other_entries.append(entry.id)

        # Build stable SemanticSections
        section_idx = 0
        
        if experience_entries:
            stable_id = SemanticSection.generate_stable_id("Experience", section_idx)
            sections.append(SemanticSection(
                id=stable_id,
                label="Experience",
                confidence=0.85,
                entry_ids=experience_entries,
                candidate_labels=[
                    {"label": "Experience", "confidence": 0.85},
                    {"label": "Work History", "confidence": 0.15}
                ]
            ))
            section_idx += 1

        if education_entries:
            stable_id = SemanticSection.generate_stable_id("Education", section_idx)
            sections.append(SemanticSection(
                id=stable_id,
                label="Education",
                confidence=0.95,
                entry_ids=education_entries,
                candidate_labels=[
                    {"label": "Education", "confidence": 0.95},
                    {"label": "Academic Credentials", "confidence": 0.05}
                ]
            ))
            section_idx += 1

        if project_entries:
            stable_id = SemanticSection.generate_stable_id("Projects", section_idx)
            sections.append(SemanticSection(
                id=stable_id,
                label="Projects",
                confidence=0.80,
                entry_ids=project_entries,
                candidate_labels=[
                    {"label": "Projects", "confidence": 0.80},
                    {"label": "Professional Projects", "confidence": 0.20}
                ]
            ))
            section_idx += 1

        if other_entries:
            stable_id = SemanticSection.generate_stable_id("Other", section_idx)
            sections.append(SemanticSection(
                id=stable_id,
                label="Other",
                confidence=0.60,
                entry_ids=other_entries,
                candidate_labels=[
                    {"label": "Other", "confidence": 0.60},
                    {"label": "Miscellany", "confidence": 0.40}
                ]
            ))

        return sections
