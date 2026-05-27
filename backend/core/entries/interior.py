"""
Interior structural coherence reconstruction for resume entry candidates.

Implements O(n) bounded local grouping heuristics:
- Block-level classification (metadata, bullet, paragraph, fragment)
- Bullet Grouping (bullet list continuity, bullet descriptions, hanging indent continuation)
- Paragraph Attachment (continuation and text block grouping)
- Metadata Span Cluster Detection
- Quality Coherence Scoring (consistency, proximity, lexical Jaccard token overlap)
"""

from __future__ import annotations

import logging
import math
import re
from typing import TYPE_CHECKING, Any

from backend.core.entries.models import (
    BulletGroup,
    BulletGroupTrace,
    CohesionSignals,
    EntryInterior,
    InteriorTrace,
    ParagraphGroup,
    RoleType,
)
from backend.core.entries.roles import get_block_font_size

if TYPE_CHECKING:
    from backend.models.entities import Block
    from backend.core.entries.models import RoleCandidate, SemanticEntryCandidate

LOGGER = logging.getLogger(__name__)


def classify_block(block: Block, roles: list[RoleCandidate]) -> str:
    """
    Classify a single block based on content, length, and roles.
    
    Priority:
    1. section_heading
    2. metadata (role_title, organization, date_range, location)
    3. bullet
    4. paragraph (long text with no role candidate)
    5. fragment (short residual text)
    """
    text = (block.text or "").strip()
    if not text:
        return "fragment"
        
    for role in roles:
        if role.role_type == RoleType.SECTION_HEADING:
            return "section_heading"
        elif role.role_type in (RoleType.ROLE_TITLE, RoleType.ORGANIZATION, RoleType.DATE_RANGE, RoleType.LOCATION):
            return "metadata"
        elif role.role_type == RoleType.BULLET:
            return "bullet"
            
    # Heuristics for bullet-like strings missing candidate roles
    if text.startswith(("•", "-", "*", "→", "●")) or bool(re.match(r"^\d+\.\s", text)):
        return "bullet"
        
    # Long text is paragraph, short is fragment
    if len(text) > 20:
        return "paragraph"
        
    return "fragment"


def calculate_jaccard_similarity(text1: str, text2: str) -> float:
    """Compute token-based Jaccard similarity (lowercase alphanumeric tokens)."""
    tokens1 = set(re.findall(r"\b\w{3,}\b", text1.lower()))
    tokens2 = set(re.findall(r"\b\w{3,}\b", text2.lower()))
    if not tokens1 or not tokens2:
        return 0.5  # Neutral default
    union = tokens1.union(tokens2)
    intersection = tokens1.intersection(tokens2)
    return len(intersection) / len(union)


def group_bullets(
    entry_id: str,
    blocks: list[Block],
    owned_indices: list[int],
    classifications: dict[int, str],
    roles_by_block: dict[int, list[RoleCandidate]],
) -> tuple[list[BulletGroup], list[BulletGroupTrace]]:
    """
    Group contiguous sequence of bullet blocks.
    Supports hanging indent descriptions (non-bullet blocks continuing an active bullet).
    """
    bullet_groups: list[BulletGroup] = []
    traces: list[BulletGroupTrace] = []
    
    active_indices: list[int] = []
    active_trace_blocks_accepted = 0
    active_trace_blocks_evaluated = 0
    active_indentation_values: list[float] = []
    active_font_sizes: list[float] = []
    active_bullet_type = "marker"
    
    def flush_active(reason: str):
        nonlocal active_indices, active_trace_blocks_accepted, active_trace_blocks_evaluated
        nonlocal active_indentation_values, active_font_sizes, active_bullet_type
        if not active_indices:
            return
            
        group_id = f"bullet_group_{entry_id}_{active_indices[0]}"
        
        # Calculate stats
        avg_indent = sum(active_indentation_values) / len(active_indentation_values) if active_indentation_values else 0.0
        indent_devs = [abs(x - avg_indent) for x in active_indentation_values]
        indent_consistency = 1.0 - (min(sum(indent_devs) / (len(indent_devs) * 10.0), 1.0) if indent_devs else 0.0)
        
        avg_font = sum(active_font_sizes) / len(active_font_sizes) if active_font_sizes else 10.0
        font_devs = [abs(f - avg_font) for f in active_font_sizes]
        typo_consistency = 1.0 - (min(sum(font_devs) / (len(font_devs) * 2.0), 1.0) if font_devs else 0.0)
        
        # Base confidence
        confidence = 0.9 if len(active_indices) > 1 else 0.7
        confidence = confidence * indent_consistency * typo_consistency
        
        bullet_groups.append(
            BulletGroup(
                group_id=group_id,
                entry_id=entry_id,
                block_indices=list(active_indices),
                bullet_type=active_bullet_type,
                indentation_level=avg_indent,
                indentation_consistency=indent_consistency,
                typography_consistency=typo_consistency,
                block_count=len(active_indices),
                confidence=confidence,
            )
        )
        
        traces.append(
            BulletGroupTrace(
                group_id=group_id,
                start_block_index=active_indices[0],
                end_block_index=active_indices[-1],
                blocks_evaluated=active_trace_blocks_evaluated,
                blocks_accepted=active_trace_blocks_accepted,
                flush_reason=reason,
                indentation_values=list(active_indentation_values),
                font_sizes=list(active_font_sizes),
            )
        )
        
        # Reset
        active_indices = []
        active_trace_blocks_accepted = 0
        active_trace_blocks_evaluated = 0
        active_indentation_values = []
        active_font_sizes = []
        active_bullet_type = "marker"

    # Walk owned blocks
    for i, idx in enumerate(owned_indices):
        block = blocks[idx]
        classification = classifications[idx]
        active_trace_blocks_evaluated += 1
        
        # Check metadata/heading breaks bullet list
        if classification in ("metadata", "section_heading"):
            flush_active("ANCHOR_HIT")
            continue
            
        is_bullet = classification == "bullet"
        
        # Check active size cap
        if len(active_indices) >= 20:
            flush_active("CAP")
            
        if is_bullet:
            block_indent = block.bbox.x0
            block_font = get_block_font_size(block) or 10.0
            
            # Detect numbered vs marker
            text = (block.text or "").strip()
            block_type = "numbered" if bool(re.match(r"^\d+\.\s", text)) else "marker"
            
            if not active_indices:
                # Start new group
                active_indices.append(idx)
                active_trace_blocks_accepted += 1
                active_indentation_values.append(block_indent)
                active_font_sizes.append(block_font)
                active_bullet_type = block_type
            else:
                # Check consistency constraints
                prev_block = blocks[active_indices[-1]]
                gap = block.bbox.y0 - prev_block.bbox.y1
                
                # Check limits
                if gap > 18.0:
                    flush_active("GAP_BREAK")
                    # Restart on this block
                    active_indices.append(idx)
                    active_trace_blocks_accepted += 1
                    active_indentation_values.append(block_indent)
                    active_font_sizes.append(block_font)
                    active_bullet_type = block_type
                    continue
                    
                indent_delta = abs(block_indent - active_indentation_values[0])
                if indent_delta > 8.0:
                    flush_active("INDENT_BREAK")
                    active_indices.append(idx)
                    active_trace_blocks_accepted += 1
                    active_indentation_values.append(block_indent)
                    active_font_sizes.append(block_font)
                    active_bullet_type = block_type
                    continue
                    
                # Accept block
                active_indices.append(idx)
                active_trace_blocks_accepted += 1
                active_indentation_values.append(block_indent)
                active_font_sizes.append(block_font)
                if block_type != active_bullet_type:
                    active_bullet_type = "mixed"
        else:
            # Non-bullet block: check if hanging description continuation
            if active_indices:
                prev_block = blocks[active_indices[-1]]
                gap = block.bbox.y0 - prev_block.bbox.y1
                
                # Close gap constraint + aligned or hanging indent (starts to the right)
                if gap <= 10.0 and block.bbox.x0 >= prev_block.bbox.x0 - 2.0:
                    active_indices.append(idx)
                    active_trace_blocks_accepted += 1
                    active_indentation_values.append(prev_block.bbox.x0)  # Use parent bullet indent
                    block_font = get_block_font_size(block) or 10.0
                    active_font_sizes.append(block_font)
                else:
                    flush_active("NON_BULLET")
            else:
                pass
                
    flush_active("END_OF_ENTRY")
    return bullet_groups, traces


def group_paragraphs(
    entry_id: str,
    blocks: list[Block],
    owned_indices: list[int],
    classifications: dict[int, str],
    bullet_indices: set[int],
) -> list[ParagraphGroup]:
    """Group consecutive paragraph blocks (excluding those absorbed by bullet groups)."""
    paragraph_groups: list[ParagraphGroup] = []
    active_indices: list[int] = []
    
    def flush_p_group():
        nonlocal active_indices
        if not active_indices:
            return
            
        group_id = f"paragraph_group_{entry_id}_{active_indices[0]}"
        
        # Determine position relative to bullets
        first_idx = active_indices[0]
        bullets_after = [idx for idx in bullet_indices if idx > first_idx]
        bullets_before = [idx for idx in bullet_indices if idx < first_idx]
        
        if bullet_indices:
            if not bullets_before:
                position = "pre_bullets"
            elif not bullets_after:
                position = "post_bullets"
            else:
                position = "post_bullets"  # Interleaved
        else:
            position = "standalone"
            
        # Coherence metrics
        fonts = [get_block_font_size(blocks[idx]) or 10.0 for idx in active_indices]
        avg_font = sum(fonts) / len(fonts)
        font_devs = [abs(f - avg_font) for f in fonts]
        typo_consistency = 1.0 - (min(sum(font_devs) / (len(font_devs) * 2.0), 1.0) if font_devs else 0.0)
        
        char_count = sum(len(blocks[idx].text or "") for idx in active_indices)
        
        paragraph_groups.append(
            ParagraphGroup(
                group_id=group_id,
                entry_id=entry_id,
                block_indices=list(active_indices),
                position=position,
                typography_consistency=typo_consistency,
                total_char_count=char_count,
                confidence=typo_consistency * 0.8,
            )
        )
        active_indices = []

    for idx in owned_indices:
        classification = classifications[idx]
        
        # Skip if block is already absorbed in a bullet group or is metadata
        if idx in bullet_indices or classification == "metadata":
            flush_p_group()
            continue
            
        if classification == "paragraph":
            if not active_indices:
                active_indices.append(idx)
            else:
                prev_block = blocks[active_indices[-1]]
                block = blocks[idx]
                gap = block.bbox.y0 - prev_block.bbox.y1
                
                # Merge constraints
                if gap <= 14.0 and abs(block.bbox.x0 - prev_block.bbox.x0) <= 8.0:
                    active_indices.append(idx)
                else:
                    flush_p_group()
                    active_indices.append(idx)
        else:
            # Fragment or other
            flush_p_group()
            
    flush_p_group()
    return paragraph_groups


def detect_metadata_span(
    owned_indices: list[int],
    classifications: dict[int, str],
) -> tuple[list[int], list[int]]:
    """Identify contiguous metadata block indices and span [first, last] indices."""
    metadata_indices = [idx for idx in owned_indices if classifications[idx] == "metadata"]
    if not metadata_indices:
        return [], []
    return metadata_indices, [metadata_indices[0], metadata_indices[-1]]


def score_entry_coherence(
    entry: SemanticEntryCandidate,
    interior: EntryInterior,
    blocks: list[Block],
) -> CohesionSignals:
    """
    Score the entry interior structural coherence.
    All scores are normalized float values between 0.0 and 1.0.
    """
    owned_indices = sorted(entry.start_block_index + i for i in range(entry.end_block_index - entry.start_block_index + 1))
    if not owned_indices:
        return CohesionSignals(
            indentation_consistency=0.0,
            typography_consistency=0.0,
            timeline_continuity=0.0,
            bullet_structure=0.0,
            organization_proximity=0.0,
            lexical_similarity=0.5,
        )
        
    # 1. Indentation consistency
    x0s = [blocks[idx].bbox.x0 for idx in owned_indices]
    avg_x0 = sum(x0s) / len(x0s)
    variance = sum((x - avg_x0) ** 2 for x in x0s) / len(x0s)
    stddev = math.sqrt(variance)
    # stddev of 0 means perfect consistency, scale down to 30pt stddev representing worst consistency
    indentation_consistency = max(0.0, 1.0 - (stddev / 30.0))
    
    # 2. Typography consistency
    font_sizes = [get_block_font_size(blocks[idx]) or 10.0 for idx in owned_indices]
    dominant_font = max(set(font_sizes), key=font_sizes.count)
    dominant_count = font_sizes.count(dominant_font)
    typography_consistency = dominant_count / len(owned_indices)
    
    # 3. Timeline continuity
    # High if dates are present
    timeline_continuity = 1.0 if entry.date_range_roles else 0.5
    
    # 4. Bullet structure
    bullet_indices_in_groups = sum(len(g.block_indices) for g in interior.bullet_groups)
    total_bullets = sum(1 for idx in owned_indices if classifications_cache.get(idx) == "bullet")
    if total_bullets > 0:
        bullet_structure = bullet_indices_in_groups / total_bullets
    else:
        bullet_structure = 1.0 if not entry.bullet_roles else 0.5
        
    # 5. Organization proximity
    # Best if org is near the start of the entry and within 2 indices of role title
    organization_proximity = 1.0
    if entry.organization_roles and entry.role_title_roles:
        org_idx = int(entry.organization_roles[0].block_id.split("_")[-1]) if "_" in entry.organization_roles[0].block_id else entry.start_block_index
        title_idx = int(entry.role_title_roles[0].block_id.split("_")[-1]) if "_" in entry.role_title_roles[0].block_id else entry.start_block_index
        dist = abs(org_idx - title_idx)
        organization_proximity = max(0.0, 1.0 - ((dist - 1) * 0.2))
    elif not entry.organization_roles and not entry.role_title_roles:
        organization_proximity = 0.5
    else:
        # One is missing
        organization_proximity = 0.3
        
    # 6. Lexical similarity (Jaccard similarity based on token overlap)
    lexical_similarity = 0.5
    if len(owned_indices) > 1:
        anchor_text = blocks[owned_indices[0]].text or ""
        similarities = []
        for idx in owned_indices[1:]:
            block_text = blocks[idx].text or ""
            similarities.append(calculate_jaccard_similarity(anchor_text, block_text))
        if similarities:
            lexical_similarity = sum(similarities) / len(similarities)
            
    return CohesionSignals(
        indentation_consistency=indentation_consistency,
        typography_consistency=typography_consistency,
        timeline_continuity=timeline_continuity,
        bullet_structure=bullet_structure,
        organization_proximity=organization_proximity,
        lexical_similarity=lexical_similarity,
    )


# Globally accessible cache for coherence signal calculations in the same thread
classifications_cache: dict[int, str] = {}


def assemble_entry_interior(
    entry: SemanticEntryCandidate,
    blocks: list[Block],
    roles_by_block: dict[int, list[RoleCandidate]],
) -> EntryInterior:
    """
    Perform a single-pass interior structural reconstruction of a SemanticEntryCandidate.
    Does not mutate original entries, runs in pure deterministic O(n).
    """
    global classifications_cache
    classifications_cache = {}
    
    # Restrict walk to blocks owned by this entry
    owned_indices = sorted(entry.start_block_index + i for i in range(entry.end_block_index - entry.start_block_index + 1))
    
    # 1. Classify owned blocks
    classifications: dict[int, str] = {}
    for idx in owned_indices:
        block = blocks[idx]
        roles = roles_by_block.get(idx, [])
        class_label = classify_block(block, roles)
        classifications[idx] = class_label
        classifications_cache[idx] = class_label
        
    # 2. Reconstruct bullet groups
    bullet_groups, bullet_traces = group_bullets(
        entry_id=entry.entry_id,
        blocks=blocks,
        owned_indices=owned_indices,
        classifications=classifications,
        roles_by_block=roles_by_block,
    )
    
    # Track which indices got absorbed into bullet groups
    bullet_absorbed_indices: set[int] = set()
    for g in bullet_groups:
        bullet_absorbed_indices.update(g.block_indices)
        
    # 3. Reconstruct paragraph groups
    paragraph_groups = group_paragraphs(
        entry_id=entry.entry_id,
        blocks=blocks,
        owned_indices=owned_indices,
        classifications=classifications,
        bullet_indices=bullet_absorbed_indices,
    )
    
    # 4. Find metadata span
    metadata_block_indices, metadata_span = detect_metadata_span(
        owned_indices=owned_indices,
        classifications=classifications,
    )
    
    # Identify unclassified fragment blocks
    all_grouped_indices = bullet_absorbed_indices.union(
        set(idx for pg in paragraph_groups for idx in pg.block_indices)
    ).union(set(metadata_block_indices))
    
    fragment_indices = [idx for idx in owned_indices if idx not in all_grouped_indices]
    
    # Calculate completeness
    has_metadata = len(metadata_block_indices) > 0
    has_bullets = len(bullet_groups) > 0
    has_paragraphs = len(paragraph_groups) > 0
    
    # Completeness heuristic: metadata + body content = complete
    completeness = 0.0
    if has_metadata:
        completeness += 0.4
    if has_bullets or has_paragraphs:
        completeness += 0.6
        
    # Build interior model
    interior = EntryInterior(
        entry_id=entry.entry_id,
        metadata_block_indices=metadata_block_indices,
        metadata_span=metadata_span,
        bullet_groups=bullet_groups,
        paragraph_groups=paragraph_groups,
        fragment_indices=fragment_indices,
        has_metadata=has_metadata,
        has_bullets=has_bullets,
        has_paragraphs=has_paragraphs,
        interior_completeness=completeness,
        classification_trace={str(k): v for k, v in classifications.items()},
    )
    
    # 5. Score Coherence
    coherence_signals = score_entry_coherence(entry, interior, blocks)
    
    # Composite coherence score formula
    weights = {
        "indentation_consistency": 0.15,
        "typography_consistency": 0.15,
        "timeline_continuity": 0.10,
        "bullet_structure": 0.25,
        "organization_proximity": 0.15,
        "lexical_similarity": 0.20,
    }
    
    comp_score = (
        coherence_signals.indentation_consistency * weights["indentation_consistency"] +
        coherence_signals.typography_consistency * weights["typography_consistency"] +
        coherence_signals.timeline_continuity * weights["timeline_continuity"] +
        coherence_signals.bullet_structure * weights["bullet_structure"] +
        coherence_signals.organization_proximity * weights["organization_proximity"] +
        coherence_signals.lexical_similarity * weights["lexical_similarity"]
    )
    
    # Populate semantic entry cohesion values
    entry.coherence_score = comp_score
    entry.coherence_signals = {
        "indentation_consistency": coherence_signals.indentation_consistency,
        "typography_consistency": coherence_signals.typography_consistency,
        "timeline_continuity": coherence_signals.timeline_continuity,
        "bullet_structure": coherence_signals.bullet_structure,
        "organization_proximity": coherence_signals.organization_proximity,
        "lexical_similarity": coherence_signals.lexical_similarity,
    }
    
    # Ambiguity detection flags
    ambiguity_flags: list[str] = []
    if completeness < 0.5:
        ambiguity_flags.append("INCOMPLETE_ENTRY")
    if len(metadata_block_indices) > 0 and len(metadata_span) == 2:
        # Check if metadata is scattered/interspersed with bullets/paragraphs
        scattered = False
        span_start, span_end = metadata_span
        for idx in range(span_start, span_end + 1):
            if idx in owned_indices and classifications[idx] not in ("metadata", "fragment"):
                scattered = True
                break
        if scattered:
            ambiguity_flags.append("SCATTERED_METADATA")
            
    # Build trace record and attach to entry candidate
    trace = InteriorTrace(
        entry_id=entry.entry_id,
        block_classifications={str(k): v for k, v in classifications.items()},
        bullet_group_traces=bullet_traces,
        paragraph_group_count=len(paragraph_groups),
        metadata_span=metadata_span,
        coherence_signals=entry.coherence_signals,
        coherence_score=comp_score,
        ambiguity_flags=ambiguity_flags,
    )
    
    # Store trace on SemanticEntryCandidate metadata dict if needed or represent inside trace logs
    entry.interior = interior
    
    return interior

