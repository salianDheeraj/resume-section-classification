"""Section-local grouping consolidation pipeline stage."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from backend.core.grouping.consolidation import consolidate_section_regions, FragmentationMetrics
from backend.core.grouping.artifacts import save_section_local_grouping_artifact
from backend.core.pipeline import PipelineContext
from backend.models import Document, ParseTrace, Region
from backend.storage.artifacts import ArtifactStore

LOGGER = logging.getLogger(__name__)


@dataclass(slots=True)
class SectionLocalGroupingStage:
    """Pipeline stage for section-local grouping consolidation."""
    store: ArtifactStore | None = None

    async def run(self, document: Document, context: PipelineContext) -> Document:
        """Apply section-local grouping consolidation."""
        result = consolidate_sections(document)
        consolidated = document.model_copy(deep=True)
        
        # Update regions in the document
        consolidated.regions = result["consolidated_regions"]
        
        # Update section region ownership
        region_by_id = {r.region_id: r for r in consolidated.regions}
        for section in consolidated.sections:
            # Remap region_ids to consolidated regions (old regions may have been merged)
            section.region_ids = [rid for rid in (section.region_ids or []) if rid in region_by_id]
            section.direct_region_ids = [rid for rid in (section.direct_region_ids or []) if rid in region_by_id]
        
        # Store metrics in metadata
        consolidated.metadata = dict(consolidated.metadata)
        consolidated.metadata["section_local_grouping"] = {
            "created_at": datetime.now(timezone.utc).isoformat(),
            "section_metrics": result["section_metrics"],
            "total_sections": len(consolidated.sections),
            "total_regions_before": result["total_regions_before"],
            "total_regions_after": len(consolidated.regions),
            "fragmentation_improvements": result["fragmentation_improvements"],
            "merge_decisions": [metric.get("merge_decisions", []) for metric in result["section_metrics"]],
        }
        
        consolidated.traces.append(
            ParseTrace(
                document_id=consolidated.document_id,
                stage="section_local_grouping",
                event="consolidation_applied",
                created_at=datetime.now(timezone.utc),
                details={
                    "total_regions_before": result["total_regions_before"],
                    "total_regions_after": len(consolidated.regions),
                    "sections_processed": len(result["section_metrics"]),
                    "improvement_summary": result["fragmentation_improvements"],
                },
            )
        )
        
        LOGGER.debug(
            "section-local grouping applied document=%s regions_before=%s regions_after=%s",
            consolidated.document_id,
            result["total_regions_before"],
            len(consolidated.regions),
        )

        if self.store is not None:
            save_section_local_grouping_artifact(self.store, consolidated)
        
        return consolidated


def consolidate_sections(document: Document) -> dict[str, Any]:
    """Consolidate regions inside each section."""
    if not document.sections:
        return {
            "consolidated_regions": document.regions,
            "section_metrics": [],
            "total_regions_before": len(document.regions),
            "fragmentation_improvements": {},
        }
    
    # Build lookup tables
    block_lookup = {block.block_id: block for page in document.pages for block in page.blocks}
    page_lookup = {page.page_index: page for page in document.pages}
    region_by_id = {r.region_id: r for r in document.regions}
    region_to_section_id = {r.region_id: None for r in document.regions}
    
    for section in document.sections:
        for region_id in (section.region_ids or []):
            region_to_section_id[region_id] = section.section_id
    
    # Track old region IDs and their consolidated replacements
    old_region_to_new: dict[str, str] = {}  # old_id -> new_id (same region if not merged)
    consolidated_regions: list[Region] = []
    section_metrics_list: list[dict[str, Any]] = []
    
    for section in document.sections:
        # Get regions owned by this section, in order
        section_region_ids = section.region_ids or []
        section_regions = [region_by_id[rid] for rid in section_region_ids if rid in region_by_id]
        
        if not section_regions:
            continue
        
        # Apply consolidation to this section's regions
        consolidated, metrics = consolidate_section_regions(
            section, section_regions, document, block_lookup, page_lookup
        )
        
        # Track region ID remapping
        for old_region in section_regions:
            # Find which consolidated region it belongs to (by matching block IDs)
            for new_region in consolidated:
                if old_region.region_id == new_region.region_id or (
                    old_region.block_ids and new_region.block_ids and old_region.block_ids[0] in new_region.block_ids
                ):
                    old_region_to_new[old_region.region_id] = new_region.region_id
                    break
            else:
                # If not found, map to first consolidated region in section
                if consolidated:
                    old_region_to_new[old_region.region_id] = consolidated[0].region_id
        
        consolidated_regions.extend(consolidated)
        section_metrics_list.append(
            {
                "section_id": section.section_id,
                "section_title": section.title,
                "section_type": section.section_type.value,
                "region_count_before": metrics.region_count_before,
                "region_count_after": metrics.region_count_after,
                "blocks_total": metrics.blocks_total,
                "avg_blocks_per_region_before": round(metrics.avg_blocks_per_region_before, 2),
                "avg_blocks_per_region_after": round(metrics.avg_blocks_per_region_after, 2),
                "fragmentation_score": round(metrics.fragmentation_score, 3),
                "consolidation_reason_codes": metrics.consolidation_reason_codes,
                "merge_decisions_count": len(metrics.merge_decisions),
                "merge_decisions": metrics.merge_decisions,
            }
        )
    
    # Compute fragmentation improvement summary
    total_before = sum(m["region_count_before"] for m in section_metrics_list)
    total_after = sum(m["region_count_after"] for m in section_metrics_list)
    avg_frag_before = (
        sum(m["avg_blocks_per_region_before"] * m["region_count_before"] for m in section_metrics_list) / total_before
        if total_before > 0
        else 0.0
    )
    avg_frag_after = (
        sum(m["avg_blocks_per_region_after"] * m["region_count_after"] for m in section_metrics_list) / total_after
        if total_after > 0
        else 0.0
    )
    
    improvements = {
        "regions_consolidated": total_before - total_after,
        "avg_blocks_per_region_before": round(avg_frag_before, 2),
        "avg_blocks_per_region_after": round(avg_frag_after, 2),
        "sections_with_improvement": sum(1 for m in section_metrics_list if m["region_count_after"] < m["region_count_before"]),
        "total_sections_processed": len(section_metrics_list),
    }
    
    return {
        "consolidated_regions": consolidated_regions,
        "section_metrics": section_metrics_list,
        "total_regions_before": total_before,
        "fragmentation_improvements": improvements,
    }
