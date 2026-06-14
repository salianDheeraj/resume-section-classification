"""
Dirty region utilities — localized invalidation management

Dirty regions track which portions of semantic state require recomputation
after a mutation is applied. They enforce the localized recomputation invariant
(I.3) by bounding recomputation scope.
"""

from datetime import datetime
from uuid import UUID, uuid4

from backend.semantic.workspace.enums import DirtyRegionType, RecomputeLevel
from backend.semantic.workspace.models import DirtyRegion, RecomputeScope


def create_entry_dirty_region(
    affected_entry_ids: list[UUID],
    affected_section_ids: list[UUID],
    mutation_id: UUID,
    reason: str,
) -> DirtyRegion:
    """
    Create a dirty region for entry mutations (relabel, split, merge).
    
    Includes the affected entries ± neighbor entries.
    
    Args:
        affected_entry_ids: Entries directly modified
        affected_section_ids: Sections containing affected entries
        mutation_id: Mutation that triggered invalidation
        reason: Human-readable reason
    
    Returns:
        DirtyRegion with entries to recompute
    """
    return DirtyRegion(
        region_id=uuid4(),
        region_type=DirtyRegionType.ENTRY,
        affected_entry_ids=sorted(set(affected_entry_ids)),
        affected_section_ids=sorted(set(affected_section_ids)),
        affected_span_ids=[],
        created_by_mutation_id=mutation_id,
        reason=reason,
        created_at=datetime.now(),
    )


def create_confidence_dirty_region(
    affected_entry_ids: list[UUID],
    mutation_id: UUID,
    reason: str,
) -> DirtyRegion:
    """
    Create a dirty region for confidence recalculation.
    
    Triggered when entry changes affect confidence scores.
    
    Args:
        affected_entry_ids: Entries with stale confidence
        mutation_id: Mutation triggering recalculation
        reason: Human-readable reason
    
    Returns:
        DirtyRegion with entries for confidence recompute
    """
    return DirtyRegion(
        region_id=uuid4(),
        region_type=DirtyRegionType.CONFIDENCE,
        affected_entry_ids=sorted(set(affected_entry_ids)),
        affected_section_ids=[],
        affected_span_ids=[],
        created_by_mutation_id=mutation_id,
        reason=reason,
        created_at=datetime.now(),
    )


def create_ambiguity_dirty_region(
    affected_entry_ids: list[UUID],
    mutation_id: UUID,
    reason: str,
) -> DirtyRegion:
    """
    Create a dirty region for ambiguity flag recalculation.
    
    Triggered when entry changes affect ambiguity detection.
    
    Args:
        affected_entry_ids: Entries with stale ambiguity flags
        mutation_id: Mutation triggering recalculation
        reason: Human-readable reason
    
    Returns:
        DirtyRegion with entries for ambiguity recompute
    """
    return DirtyRegion(
        region_id=uuid4(),
        region_type=DirtyRegionType.AMBIGUITY,
        affected_entry_ids=sorted(set(affected_entry_ids)),
        affected_section_ids=[],
        affected_span_ids=[],
        created_by_mutation_id=mutation_id,
        reason=reason,
        created_at=datetime.now(),
    )


def create_section_dirty_region(
    affected_section_ids: list[UUID],
    affected_entry_ids: list[UUID],
    mutation_id: UUID,
    reason: str,
) -> DirtyRegion:
    """
    Create a dirty region for section-level changes.
    
    Triggered by move_entry_to_section, relabel_section mutations.
    
    Args:
        affected_section_ids: Sections requiring recomputation
        affected_entry_ids: Entries affected by section changes
        mutation_id: Mutation triggering invalidation
        reason: Human-readable reason
    
    Returns:
        DirtyRegion with sections to recompute
    """
    return DirtyRegion(
        region_id=uuid4(),
        region_type=DirtyRegionType.SECTION,
        affected_entry_ids=sorted(set(affected_entry_ids)),
        affected_section_ids=sorted(set(affected_section_ids)),
        affected_span_ids=[],
        created_by_mutation_id=mutation_id,
        reason=reason,
        created_at=datetime.now(),
    )


def merge_dirty_regions(
    regions: list[DirtyRegion],
) -> list[DirtyRegion]:
    """
    Deduplicate and merge identical dirty regions.
    
    Rules:
    - Same region type + same affected entries = deduplicate
    - Different types or different entries = keep separate
    - Deterministic ordering
    
    Args:
        regions: List of potentially overlapping regions
    
    Returns:
        Deduplicated regions (deterministically sorted)
    """
    if not regions:
        return []

    # Group by (region_type, frozenset of entries)
    by_signature: dict[tuple, list[DirtyRegion]] = {}
    
    for region in regions:
        sig = (region.region_type, frozenset(region.affected_entry_ids))
        if sig not in by_signature:
            by_signature[sig] = []
        by_signature[sig].append(region)

    # Merge only identical regions (same type + same entries)
    merged = []
    for (region_type, entry_sig), regions_of_sig in by_signature.items():
        if not regions_of_sig:
            continue

        if len(regions_of_sig) == 1:
            # No duplicates, keep original
            merged.append(regions_of_sig[0])
        else:
            # Merge duplicates
            first = regions_of_sig[0]
            merged_region = DirtyRegion(
                region_id=uuid4(),
                region_type=region_type,
                affected_entry_ids=sorted(first.affected_entry_ids),
                affected_section_ids=sorted(
                    set().union(
                        *(r.affected_section_ids for r in regions_of_sig)
                    )
                ),
                affected_span_ids=sorted(
                    set().union(*(r.affected_span_ids for r in regions_of_sig))
                ),
                created_by_mutation_id=first.created_by_mutation_id,
                reason=f"Merged {len(regions_of_sig)} identical regions",
                created_at=datetime.now(),
            )
            merged.append(merged_region)

    # Sort deterministically
    return sorted(
        merged,
        key=lambda r: (
            r.region_type.value,
            len(r.affected_entry_ids),
            str(r.created_by_mutation_id),
        ),
    )


def create_recompute_scope(
    dirty_regions: list[DirtyRegion],
    mutation_id: UUID,
    level: RecomputeLevel = RecomputeLevel.ENTRY_NEIGHBORS,
) -> RecomputeScope:
    """
    Create explicit recomputation scope from dirty regions.
    
    Collects all affected entities from dirty regions and bundles them
    into a bounded recomputation scope.
    
    Rules (Invariant I.3):
    - Scope must be bounded (max 100 entries, 20 sections)
    - Scope must be local (neighbors only)
    - Scope must be deterministic (sorted)
    
    Args:
        dirty_regions: Regions needing recomputation
        mutation_id: Mutation triggering recompute
        level: Recomputation level/strategy
    
    Returns:
        Bounded, deterministic recomputation scope
    
    Raises:
        ValueError: If scope would exceed bounds
    """
    # Collect all affected entities
    all_entries = set()
    all_sections = set()
    all_spans = set()

    for region in dirty_regions:
        all_entries.update(region.affected_entry_ids)
        all_sections.update(region.affected_section_ids)
        all_spans.update(region.affected_span_ids)

    # Verify bounds
    if len(all_entries) > 100:
        raise ValueError(
            f"Recompute scope would be too large: {len(all_entries)} entries "
            f"(max 100). This violates localization invariant I.3."
        )
    if len(all_sections) > 20:
        raise ValueError(
            f"Recompute scope would be too large: {len(all_sections)} sections "
            f"(max 20). This violates localization invariant I.3."
        )

    # Determine radius
    radius = 0
    if level == RecomputeLevel.ENTRY_NEIGHBORS:
        radius = 2
    elif level == RecomputeLevel.SECTION_BOUNDARY:
        radius = 1

    scope = RecomputeScope(
        recompute_scope_id=uuid4(),
        entry_ids=sorted(all_entries),
        section_ids=sorted(all_sections),
        span_ids=sorted(all_spans),
        level=level,
        radius=radius,
        triggered_by_mutation_id=mutation_id,
        created_at=datetime.now(),
    )

    # Verify scope is bounded
    if not scope.is_bounded():
        raise ValueError(
            f"Recompute scope exceeds bounds: {scope.get_bounded_entry_count()} entries. "
            f"This violates localization invariant I.3."
        )

    return scope


def validate_no_duplicate_regions(regions: list[DirtyRegion]) -> bool:
    """
    Validate no duplicate dirty regions exist.
    
    Duplicates are detected as: same region_type + same affected_entry_ids,
    even if region_id differs.
    
    Args:
        regions: List of dirty regions
    
    Returns:
        True if no duplicates
    
    Raises:
        ValueError: If duplicates detected
    """
    seen = set()

    for region in regions:
        # Signature is (type, frozenset of entry ids)
        region_key = (
            region.region_type,
            frozenset(region.affected_entry_ids),
        )

        if region_key in seen:
            raise ValueError(
                f"Duplicate dirty region detected: type={region.region_type.value}, "
                f"entries={sorted(region.affected_entry_ids)}. "
                f"This indicates a logic error in dirty region creation."
            )

        seen.add(region_key)

    return True
