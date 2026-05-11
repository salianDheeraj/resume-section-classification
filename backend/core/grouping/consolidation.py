"""Section-local grouping consolidation.

Consolidates overly-fragmented regions inside established sections.
Runs after section reconstruction to reduce intra-section fragmentation
while respecting section boundaries.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from statistics import median
from typing import Any

from backend.models import BoundingBox, Block, Document, Page, Region, Section


class GroupingProfile(str, Enum):
    """Section-specific grouping profiles."""
    DEFAULT = "default"
    PROJECTS = "projects"
    TECHNICAL_SKILLS = "skills"
    ACHIEVEMENTS = "achievements"
    INTERNSHIP = "internship"


@dataclass(slots=True)
class FragmentationMetrics:
    """Metrics for intra-section fragmentation."""
    section_title: str
    region_count_before: int
    region_count_after: int
    blocks_total: int
    avg_blocks_per_region_before: float
    avg_blocks_per_region_after: float
    fragmentation_score: float  # Higher = more fragmented (0.0 = ideal, 1.0 = worst)
    consolidation_reason_codes: list[str]
    merge_decisions: list[dict[str, Any]]


def select_profile(section: Section) -> GroupingProfile:
    """Select grouping profile for a section based on section type."""
    section_type_str = section.section_type.value if section.section_type else ""
    
    if "project" in section_type_str:
        return GroupingProfile.PROJECTS
    if "skill" in section_type_str or "technical" in section_type_str:
        return GroupingProfile.TECHNICAL_SKILLS
    if "achievement" in section_type_str or "award" in section_type_str:
        return GroupingProfile.ACHIEVEMENTS
    if "internship" in section_type_str:
        return GroupingProfile.INTERNSHIP
    
    return GroupingProfile.DEFAULT


def consolidate_section_regions(
    section: Section,
    regions: list[Region],
    document: Document,
    block_lookup: dict[str, Block],
    page_lookup: dict[int, Page],
) -> tuple[list[Region], FragmentationMetrics]:
    """
    Consolidate overly-fragmented regions inside a section.
    
    Merges adjacent regions within the section with relaxed thresholds
    based on section type.
    
    Args:
        section: Section to consolidate
        regions: All regions in the section (in document order)
        document: Full document for context
        block_lookup: Map of block_id -> Block
        page_lookup: Map of page_index -> Page
    
    Returns:
        (consolidated_regions, metrics)
    """
    if not regions:
        return (
            [],
            FragmentationMetrics(
                section_title=section.title,
                region_count_before=0,
                region_count_after=0,
                blocks_total=0,
                avg_blocks_per_region_before=0.0,
                avg_blocks_per_region_after=0.0,
                fragmentation_score=0.0,
                consolidation_reason_codes=["EMPTY_SECTION"],
                merge_decisions=[],
            ),
        )

    profile = select_profile(section)
    merge_decisions: list[dict[str, Any]] = []
    metrics = {
        "profile": profile.value,
        "section_title": section.title,
        "region_count_before": len(regions),
        "blocks_total": sum(len(r.block_ids) for r in regions),
        "merge_decisions": merge_decisions,
    }

    # Apply profile-specific consolidation
    if profile == GroupingProfile.PROJECTS:
        consolidated = _consolidate_projects(regions, block_lookup, page_lookup, merge_decisions)
    elif profile == GroupingProfile.TECHNICAL_SKILLS:
        consolidated = _consolidate_skills(regions, block_lookup, page_lookup, merge_decisions)
    elif profile == GroupingProfile.ACHIEVEMENTS:
        consolidated = _consolidate_achievements(regions, block_lookup, page_lookup, merge_decisions)
    elif profile == GroupingProfile.INTERNSHIP:
        consolidated = _consolidate_internship(regions, block_lookup, page_lookup, merge_decisions)
    else:
        consolidated = _consolidate_default(regions, block_lookup, page_lookup, merge_decisions)

    # Compute fragmentation score
    before_avg = metrics["blocks_total"] / len(regions) if regions else 0.0
    after_avg = metrics["blocks_total"] / len(consolidated) if consolidated else 1.0
    fragmentation_before = _fragmentation_score(len(regions), before_avg)
    fragmentation_after = _fragmentation_score(len(consolidated), after_avg)

    reason_codes = [profile.value.upper()]
    if len(consolidated) < len(regions):
        reason_codes.append(f"CONSOLIDATED_{len(regions)}_TO_{len(consolidated)}")
    if fragmentation_after < 0.3:
        reason_codes.append("GOOD_COHERENCE")
    elif fragmentation_after > 0.7:
        reason_codes.append("WARNING_STILL_FRAGMENTED")

    return (
        consolidated,
        FragmentationMetrics(
            section_title=section.title,
            region_count_before=len(regions),
            region_count_after=len(consolidated),
            blocks_total=metrics["blocks_total"],
            avg_blocks_per_region_before=before_avg,
            avg_blocks_per_region_after=after_avg,
            fragmentation_score=fragmentation_after,
            consolidation_reason_codes=reason_codes,
            merge_decisions=merge_decisions,
        ),
    )


def _consolidate_projects(
    regions: list[Region],
    block_lookup: dict[str, Block],
    page_lookup: dict[int, Page],
    merge_decisions: list[dict[str, Any]],
) -> list[Region]:
    """
    Consolidate PROJECTS section.
    
    Tolerant grouping: merges descriptions, tech stacks, links with projects.
    Preserves bullet chain coherence.
    """
    if not regions:
        return []

    # Merge adjacent regions with high tolerance for spacing
    consolidated: list[Region] = [regions[0]]

    for current in regions[1:]:
        previous = consolidated[-1]
        should_merge, reason = _should_merge_projects(
            previous, current, block_lookup, page_lookup
        )

        if should_merge:
            merged = _merge_regions(previous, current)
            consolidated[-1] = merged
            merge_decisions.append({
                "previous_id": previous.region_id,
                "current_id": current.region_id,
                "merged_id": merged.region_id,
                "reason": reason,
            })
        else:
            consolidated.append(current)

    return consolidated


def _consolidate_skills(
    regions: list[Region],
    block_lookup: dict[str, Block],
    page_lookup: dict[int, Page],
    merge_decisions: list[dict[str, Any]],
) -> list[Region]:
    """
    Consolidate TECHNICAL_SKILLS section.
    
    Compact grouping: merges skill items tightly.
    """
    if not regions:
        return []

    consolidated: list[Region] = [regions[0]]

    for current in regions[1:]:
        previous = consolidated[-1]
        should_merge, reason = _should_merge_skills(
            previous, current, block_lookup, page_lookup
        )

        if should_merge:
            merged = _merge_regions(previous, current)
            consolidated[-1] = merged
            merge_decisions.append({
                "previous_id": previous.region_id,
                "current_id": current.region_id,
                "merged_id": merged.region_id,
                "reason": reason,
            })
        else:
            consolidated.append(current)

    return consolidated


def _consolidate_achievements(
    regions: list[Region],
    block_lookup: dict[str, Block],
    page_lookup: dict[int, Page],
    merge_decisions: list[dict[str, Any]],
) -> list[Region]:
    """
    Consolidate ACHIEVEMENTS section.
    
    Preserves bullet chains but merges closely-spaced items.
    """
    if not regions:
        return []

    consolidated: list[Region] = [regions[0]]

    for current in regions[1:]:
        previous = consolidated[-1]
        should_merge, reason = _should_merge_achievements(
            previous, current, block_lookup, page_lookup
        )

        if should_merge:
            merged = _merge_regions(previous, current)
            consolidated[-1] = merged
            merge_decisions.append({
                "previous_id": previous.region_id,
                "current_id": current.region_id,
                "merged_id": merged.region_id,
                "reason": reason,
            })
        else:
            consolidated.append(current)

    return consolidated


def _consolidate_internship(
    regions: list[Region],
    block_lookup: dict[str, Block],
    page_lookup: dict[int, Page],
    merge_decisions: list[dict[str, Any]],
) -> list[Region]:
    """
    Consolidate INTERNSHIP section.
    
    Similar to projects: tolerant grouping with role/company/duration coherence.
    """
    return _consolidate_projects(regions, block_lookup, page_lookup, merge_decisions)


def _consolidate_default(
    regions: list[Region],
    block_lookup: dict[str, Block],
    page_lookup: dict[int, Page],
    merge_decisions: list[dict[str, Any]],
) -> list[Region]:
    """
    Default consolidation: moderate merging with baseline continuity rules.
    """
    if not regions:
        return []

    consolidated: list[Region] = [regions[0]]

    for current in regions[1:]:
        previous = consolidated[-1]
        should_merge, reason = _should_merge_default(
            previous, current, block_lookup, page_lookup
        )

        if should_merge:
            merged = _merge_regions(previous, current)
            consolidated[-1] = merged
            merge_decisions.append({
                "previous_id": previous.region_id,
                "current_id": current.region_id,
                "merged_id": merged.region_id,
                "reason": reason,
            })
        else:
            consolidated.append(current)

    return consolidated


def _should_merge_projects(
    previous: Region, current: Region, block_lookup: dict[str, Block], page_lookup: dict[int, Page]
) -> tuple[bool, str]:
    """
    Decide whether to merge two regions in PROJECTS section.
    
    Tolerant: merge if spacing is reasonable and alignment is consistent.
    """
    if previous.page_index != current.page_index:
        return False, "DIFFERENT_PAGES"

    page = page_lookup.get(current.page_index)
    if page is None or page.height is None or page.height <= 0:
        return False, "NO_PAGE_INFO"

    gap = max(0.0, current.bbox.y0 - previous.bbox.y1)
    gap_limit = max(page.height * 0.15, 60.0)  # Tolerant for projects

    if gap > gap_limit:
        return False, f"GAP_TOO_LARGE_{gap:.1f}"

    # Alignment check
    x_shift = abs(current.bbox.x0 - previous.bbox.x0)
    alignment_limit = max(page.width * 0.15, 20.0) if page.width else 20.0
    
    if x_shift > alignment_limit:
        return False, f"MISALIGNED_{x_shift:.1f}"

    # Width consistency
    width_delta = abs(current.bbox.width - previous.bbox.width)
    width_limit = max(page.width * 0.25, 40.0) if page.width else 40.0
    
    if width_delta > width_limit:
        return False, f"WIDTH_MISMATCH_{width_delta:.1f}"

    return True, "CONTINUITY_ACCEPTED"


def _should_merge_skills(
    previous: Region, current: Region, block_lookup: dict[str, Block], page_lookup: dict[int, Page]
) -> tuple[bool, str]:
    """
    Decide whether to merge two regions in TECHNICAL_SKILLS section.
    
    Compact: merge tightly with minimal spacing tolerance.
    """
    if previous.page_index != current.page_index:
        return False, "DIFFERENT_PAGES"

    page = page_lookup.get(current.page_index)
    if page is None or page.height is None or page.height <= 0:
        return False, "NO_PAGE_INFO"

    gap = max(0.0, current.bbox.y0 - previous.bbox.y1)
    gap_limit = max(page.height * 0.08, 30.0)  # Tight for skills

    if gap > gap_limit:
        return False, f"GAP_TOO_LARGE_{gap:.1f}"

    x_shift = abs(current.bbox.x0 - previous.bbox.x0)
    alignment_limit = max(page.width * 0.12, 15.0) if page.width else 15.0
    
    if x_shift > alignment_limit:
        return False, f"MISALIGNED_{x_shift:.1f}"

    return True, "COMPACT_ACCEPTED"


def _should_merge_achievements(
    previous: Region, current: Region, block_lookup: dict[str, Block], page_lookup: dict[int, Page]
) -> tuple[bool, str]:
    """
    Decide whether to merge two regions in ACHIEVEMENTS section.
    
    Moderate: preserve bullet chain but merge close items.
    """
    if previous.page_index != current.page_index:
        return False, "DIFFERENT_PAGES"

    page = page_lookup.get(current.page_index)
    if page is None or page.height is None or page.height <= 0:
        return False, "NO_PAGE_INFO"

    gap = max(0.0, current.bbox.y0 - previous.bbox.y1)
    gap_limit = max(page.height * 0.12, 45.0)  # Moderate

    if gap > gap_limit:
        return False, f"GAP_TOO_LARGE_{gap:.1f}"

    x_shift = abs(current.bbox.x0 - previous.bbox.x0)
    alignment_limit = max(page.width * 0.13, 18.0) if page.width else 18.0
    
    if x_shift > alignment_limit:
        return False, f"MISALIGNED_{x_shift:.1f}"

    return True, "BULLET_CHAIN_ACCEPTED"


def _should_merge_default(
    previous: Region, current: Region, block_lookup: dict[str, Block], page_lookup: dict[int, Page]
) -> tuple[bool, str]:
    """
    Default merge decision: moderate continuity rules.
    """
    if previous.page_index != current.page_index:
        return False, "DIFFERENT_PAGES"

    page = page_lookup.get(current.page_index)
    if page is None or page.height is None or page.height <= 0:
        return False, "NO_PAGE_INFO"

    gap = max(0.0, current.bbox.y0 - previous.bbox.y1)
    gap_limit = max(page.height * 0.10, 38.0)

    if gap > gap_limit:
        return False, f"GAP_TOO_LARGE_{gap:.1f}"

    return True, "DEFAULT_CONTINUITY"


def _merge_regions(r1: Region, r2: Region) -> Region:
    """Merge two regions into one."""
    merged_bbox = BoundingBox(
        x0=min(r1.bbox.x0, r2.bbox.x0),
        y0=min(r1.bbox.y0, r2.bbox.y0),
        x1=max(r1.bbox.x1, r2.bbox.x1),
        y1=max(r1.bbox.y1, r2.bbox.y1),
    )
    merged_block_ids = list(dict.fromkeys(r1.block_ids + r2.block_ids))
    merged_confidence = (r1.confidence or 0.5 + r2.confidence or 0.5) / 2.0

    return Region(
        region_id=r1.region_id,  # Keep first region's ID
        page_index=r1.page_index,
        bbox=merged_bbox,
        raw_bbox=r1.raw_bbox,
        normalized_bbox=r1.normalized_bbox,
        block_ids=merged_block_ids,
        label=r1.label or r2.label,
        confidence=merged_confidence,
        trace_ids=list(dict.fromkeys((r1.trace_ids or []) + (r2.trace_ids or []))),
    )


def _fragmentation_score(region_count: int, avg_blocks_per_region: float) -> float:
    """
    Compute fragmentation score (0.0 = ideal, 1.0 = worst).
    
    Higher score indicates more fragmentation.
    """
    if region_count == 0:
        return 0.0
    
    # Penalize many small regions
    if avg_blocks_per_region < 1.5:
        return min(1.0, 1.0 - (avg_blocks_per_region / 3.0))
    elif avg_blocks_per_region < 2.0:
        return 0.3
    elif avg_blocks_per_region < 3.0:
        return 0.15
    else:
        return 0.0
