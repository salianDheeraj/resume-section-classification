"""
Recompute scope — bounded locality boundaries

Purpose:
- Define localized regions requiring recomputation
- Prevent global document invalidation
- Enable bounded neighborhood calculation
"""

from datetime import datetime
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field

from backend.semantic.workspace.enums import RecomputeLevel


class RecomputeScopeNeighborhood(BaseModel):
    """Bounded neighborhood of entries/sections affected by recomputation"""

    model_config = ConfigDict(frozen=True)

    # Core entries requiring recomputation
    core_entry_ids: list[UUID] = Field(
        description="Primary entries requiring recomputation (sorted)"
    )
    core_section_ids: list[UUID] = Field(
        description="Primary sections requiring recomputation (sorted)"
    )

    # Neighboring entries (bounded)
    neighbor_entry_ids: list[UUID] = Field(
        default_factory=list, description="Neighboring entries in radius (sorted)"
    )
    neighbor_section_ids: list[UUID] = Field(
        default_factory=list, description="Neighboring sections (sorted)"
    )

    # Boundaries
    radius: int = Field(default=2, description="Neighborhood radius in entries")
    max_entries: int = Field(default=100, description="Maximum entries in scope")
    max_sections: int = Field(default=20, description="Maximum sections in scope")

    def is_bounded(self) -> bool:
        """Verify scope is bounded (not full document)"""
        total_entries = len(self.core_entry_ids) + len(self.neighbor_entry_ids)
        total_sections = len(self.core_section_ids) + len(self.neighbor_section_ids)

        return (
            total_entries <= self.max_entries
            and total_sections <= self.max_sections
            and self.radius <= 5
        )


class ScopeValidationError(ValueError):
    """Raised when recompute scope violates constraints"""

    pass


def validate_scope_bounded(
    neighborhood: RecomputeScopeNeighborhood,
) -> bool:
    """
    Verify recompute scope is bounded (not full document).
    
    Checks:
    - Core + neighbors ≤ max_entries
    - Sections ≤ max_sections
    - Radius is reasonable (0-5)
    
    Args:
        neighborhood: Scope to validate
    
    Returns:
        True if bounded
    
    Raises:
        ScopeValidationError: If unbounded
    """
    total_entries = len(neighborhood.core_entry_ids) + len(neighborhood.neighbor_entry_ids)
    total_sections = len(neighborhood.core_section_ids) + len(neighborhood.neighbor_section_ids)

    if total_entries > neighborhood.max_entries:
        raise ScopeValidationError(
            f"Scope exceeds entry limit: {total_entries} > {neighborhood.max_entries}"
        )

    if total_sections > neighborhood.max_sections:
        raise ScopeValidationError(
            f"Scope exceeds section limit: {total_sections} > {neighborhood.max_sections}"
        )

    if neighborhood.radius > 5:
        raise ScopeValidationError(
            f"Radius too large: {neighborhood.radius} > 5"
        )

    return True


def create_neighborhood(
    core_entry_ids: list[UUID],
    core_section_ids: list[UUID],
    neighbor_entry_ids: list[UUID] | None = None,
    neighbor_section_ids: list[UUID] | None = None,
    radius: int = 2,
) -> RecomputeScopeNeighborhood:
    """
    Create bounded recompute neighborhood.
    
    Args:
        core_entry_ids: Entries directly affected
        core_section_ids: Sections directly affected
        neighbor_entry_ids: Optional neighboring entries
        neighbor_section_ids: Optional neighboring sections
        radius: Neighborhood radius
    
    Returns:
        Immutable RecomputeScopeNeighborhood
    
    Raises:
        ScopeValidationError: If scope unbounded
    """
    neighborhood = RecomputeScopeNeighborhood(
        core_entry_ids=sorted(core_entry_ids),
        core_section_ids=sorted(core_section_ids),
        neighbor_entry_ids=sorted(neighbor_entry_ids or []),
        neighbor_section_ids=sorted(neighbor_section_ids or []),
        radius=radius,
    )

    validate_scope_bounded(neighborhood)
    return neighborhood


def get_full_scope_entry_ids(neighborhood: RecomputeScopeNeighborhood) -> list[UUID]:
    """Get all entries in scope (core + neighbors)"""
    return sorted(set(neighborhood.core_entry_ids + neighborhood.neighbor_entry_ids))


def get_full_scope_section_ids(neighborhood: RecomputeScopeNeighborhood) -> list[UUID]:
    """Get all sections in scope (core + neighbors)"""
    return sorted(set(neighborhood.core_section_ids + neighborhood.neighbor_section_ids))
