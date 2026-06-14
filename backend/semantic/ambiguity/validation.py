"""
Validation for ambiguity overlays and projections.
"""

from __future__ import annotations

from uuid import UUID

from backend.semantic.workspace.models import SemanticWorkspace

from .overlays import AmbiguityOverlay


class AmbiguityValidationError(ValueError):
    pass


class AmbiguityValidator:
    def validate_overlays(
        self,
        workspace: SemanticWorkspace,
        overlays: list[AmbiguityOverlay],
    ) -> bool:
        seen_ids: set[UUID] = set()
        previous_key: tuple[str, list[str], str] | None = None
        for overlay in overlays:
            if overlay.overlay_id in seen_ids:
                raise AmbiguityValidationError(f"Duplicate overlay ID {overlay.overlay_id}")
            seen_ids.add(overlay.overlay_id)

            if not (0.0 <= overlay.confidence_spread <= 1.0):
                raise AmbiguityValidationError(
                    f"Confidence spread out of bounds: {overlay.confidence_spread}"
                )

            for entry_id in overlay.affected_entry_ids:
                if entry_id not in workspace.current_entry_ids:
                    raise AmbiguityValidationError(f"Orphan entry reference {entry_id}")

            for section_id in overlay.affected_section_ids:
                if section_id not in workspace.current_section_ids:
                    raise AmbiguityValidationError(f"Orphan section reference {section_id}")

            if any(not label for label in overlay.candidate_labels):
                raise AmbiguityValidationError("Candidate labels must be non-empty")

            current_key = (
                overlay.ambiguity_type,
                [str(entry_id) for entry_id in overlay.affected_entry_ids],
                str(overlay.overlay_id),
            )
            if previous_key is not None and current_key < previous_key:
                raise AmbiguityValidationError("Overlays must be deterministically ordered")
            previous_key = current_key

        return True
