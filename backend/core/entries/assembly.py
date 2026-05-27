"""
Entry assembly engine for semantic entry detection.

Transforms role candidates into entry boundaries using deterministic,
bounded local reasoning with veto rules and penalty modifiers.

Algorithm (5 phases):
1. find_entry_anchors() - detect high-confidence anchor roles
2. extend_entry_from_anchor() - extend boundaries downward
3. resolve_overlapping_entries() - handle boundary conflicts
4. score_boundary() - confidence scoring
5. detect_ambiguities() - mark warnings and edge cases
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from backend.core.entries.models import (
    RoleCandidate,
    EntryBoundaryCandidate,
    SemanticEntryCandidate,
    RoleType,
    BlockContinuationTrace,
    EntryExtensionTrace,
)

if TYPE_CHECKING:
    from backend.models.entities import Block


@dataclass
class ContinuationState:
    """Accumulated continuation evidence during entry extension."""
    
    # Core momentum
    running_confidence: float = 0.0      # EMA of block attachment confidences
    blocks_attached: int = 0             # Count of blocks successfully attached
    
    # Structural streaks
    bullet_chain_length: int = 0         # Consecutive bullet-typed blocks
    consistent_indent_streak: int = 0    # Consecutive blocks at same x0 (±5pt)
    consistent_font_streak: int = 0      # Consecutive blocks with same font size
    
    # Layout memory
    last_x0: float = 0.0                 # x0 of most recently attached block
    last_font_size: float | None = None  # Font size of most recently attached block
    anchor_x0: float = 0.0              # x0 of the anchor block (reference indent)
    
    # Accumulated vertical span
    total_height: float = 0.0            # Current entry vertical span


# ============================================================================
# CONSTANTS
# ============================================================================

# Bounded decay constants
DECAY_HALF_LIFE = 50.0  # Points at which confidence decays to 85%
MAX_ENTRY_HEIGHT = 500.0  # Raised from 300 to 500 to support multi-block entries
DECAY_BASE = 0.85


# ============================================================================
# VETO RULES
# ============================================================================

@dataclass
class VetoSignal:
    """Signal that forces entry boundary break."""
    
    rule_name: str
    block_index: int
    reason: str
    severity: str  # "hard" (forces break) or "soft" (applies penalty)


def check_veto_rules(
    current_block: Block,
    prev_block: Block | None,
    blocks: list[Block],
    current_idx: int,
    custom_gap_threshold: float | None = None,
) -> VetoSignal | None:
    """
    Check if entry should break at current block.
    
    Hard veto rules (force break):
    - Section heading detected
    - Large vertical gap (>50pt or custom threshold)
    - Page boundary (y0 resets)
    - Column boundary (x0 shift >100pt)
    """
    
    # Rule 1: Section heading = hard break
    from backend.core.entries.roles import detect_section_heading
    if detect_section_heading(current_block) is not None:
        return VetoSignal(
            rule_name="SECTION_HEADING",
            block_index=current_idx,
            reason=f"Section heading detected: {current_block.text}",
            severity="hard",
        )
    
    if prev_block is None:
        return None
    
    # Rule 2: Large vertical gap (>50pt or custom threshold)
    gap_threshold = custom_gap_threshold or 50.0
    gap = current_block.bbox.y0 - prev_block.bbox.y1
    if gap > gap_threshold:
        return VetoSignal(
            rule_name="LARGE_GAP",
            block_index=current_idx,
            reason=f"Large vertical gap: {gap:.1f}pt (threshold: {gap_threshold:.1f}pt)",
            severity="hard",
        )
    
    # Rule 3: Page boundary (y0 resets or significant jump)
    if current_block.bbox.y0 < prev_block.bbox.y0 - 100:
        return VetoSignal(
            rule_name="PAGE_BOUNDARY",
            block_index=current_idx,
            reason="Detected page boundary (y-coordinate reset)",
            severity="hard",
        )
    
    # Rule 4: Column boundary (x0 shift)
    x_shift = abs(current_block.bbox.x0 - prev_block.bbox.x0)
    if x_shift > 100.0:
        return VetoSignal(
            rule_name="COLUMN_BOUNDARY",
            block_index=current_idx,
            reason=f"Column shift detected: {x_shift:.1f}pt",
            severity="hard",
        )
    
    return None


# ============================================================================
# PENALTY MODIFIERS
# ============================================================================

def calculate_continuation_penalty(
    prev_role: RoleCandidate,
    curr_role: RoleCandidate,
    gap_pts: float,
) -> float:
    """
    Calculate penalty for block continuation.
    
    Factors:
    - Role type transition (metadata → topic shift penalty)
    - Gap distance (geometric decay)
    - Role confidence
    
    Returns: penalty multiplier (0.0 to 1.0)
    """
    
    # Metadata transitions (date → org) get penalty
    metadata_roles = {RoleType.DATE_RANGE, RoleType.ORGANIZATION, RoleType.SECTION_HEADING}
    if prev_role.role_type in metadata_roles and curr_role.role_type not in metadata_roles:
        metadata_penalty = 0.6
    elif curr_role.role_type in metadata_roles:
        metadata_penalty = 0.6
    else:
        metadata_penalty = 1.0
    
    # Topic shift: bullet → title is uncommon
    if prev_role.role_type == RoleType.BULLET and curr_role.role_type == RoleType.ROLE_TITLE:
        topic_penalty = 0.5
    else:
        topic_penalty = 1.0
    
    # Distance decay
    distance_decay = DECAY_BASE ** (gap_pts / DECAY_HALF_LIFE)
    
    # Cap very far blocks
    if gap_pts > 200:
        distance_decay = min(distance_decay, 0.1)
    
    return metadata_penalty * topic_penalty * distance_decay


# ============================================================================
# ENTRY ASSEMBLY ENGINE
# ============================================================================

class EntryAssemblyEngine:
    """
    Assembles entry boundaries from role candidates.
    
    Algorithm:
    1. Find entry anchors (high-confidence roles)
    2. Extend from anchors downward
    3. Resolve overlapping entries
    4. Score boundaries
    5. Detect ambiguities
    """
    
    def __init__(self, blocks: list[Block], role_candidates: list[RoleCandidate]):
        """
        Initialize engine with blocks and role candidates.
        
        Args:
            blocks: List of document blocks
            role_candidates: List of detected role candidates
        """
        self.blocks = blocks
        self.role_candidates = role_candidates
        
        # Build index: block_index → role candidates
        self.roles_by_block: dict[int, list[RoleCandidate]] = {}
        for role in role_candidates:
            # Extract block_index from block_id if needed
            block_idx = getattr(role, '_block_index', None)
            if block_idx is None:
                # Fallback: search blocks for matching block_id
                for i, b in enumerate(blocks):
                    if b.block_id == role.block_id:
                        block_idx = i
                        break
            
            if block_idx is not None:
                if block_idx not in self.roles_by_block:
                    self.roles_by_block[block_idx] = []
                self.roles_by_block[block_idx].append(role)
    
    def assemble(self) -> list[SemanticEntryCandidate]:
        """
        Assemble entry candidates from role candidates.
        
        Returns: List of semantic entry candidates
        """
        
        # Phase 1: Find entry anchors
        anchors = self._find_entry_anchors()
        
        # Phase 2: Extend from anchors
        entries = []
        processed_blocks = set()
        
        for anchor_idx in anchors:
            if anchor_idx in processed_blocks:
                continue
            
            entry = self._extend_entry_from_anchor(anchor_idx, processed_blocks)
            entries.append(entry)
            processed_blocks.update(entry.block_ownership.keys())
        
        # Phase 3: Residual Block Ownership Pass
        # Find all unowned blocks and associate them with the nearest entry in the same section
        all_owned_indices = set()
        for entry in entries:
            all_owned_indices.update(int(k) for k in entry.block_ownership.keys())
            
        for idx in range(len(self.blocks)):
            if idx in all_owned_indices:
                continue
                
            block = self.blocks[idx]
            from backend.core.entries.roles import detect_section_heading
            if detect_section_heading(block) is not None:
                continue
                
            block_section = self._find_section_id_for_anchor(idx)
            if block_section == "section_default":
                continue
                
            # Find all entries in this same section
            section_entries = [e for e in entries if e.section_id == block_section]
            if not section_entries:
                continue
                
            # Find the closest entry in the section
            closest_entry = None
            min_dist = float("inf")
            for entry in section_entries:
                dist = min(abs(idx - entry.start_block_index), abs(idx - entry.end_block_index))
                if dist < min_dist:
                    min_dist = dist
                    closest_entry = entry
                    
            if closest_entry is not None and min_dist <= 5:
                decay = DECAY_BASE ** min_dist
                closest_entry.block_ownership[str(idx)] = max(0.1, 0.4 * decay)
                closest_entry.start_block_index = min(closest_entry.start_block_index, idx)
                closest_entry.end_block_index = max(closest_entry.end_block_index, idx)
        
        # Phase 4: Score boundaries
        for entry in entries:
            entry.boundary_confidence = self._score_boundary(entry)
        
        # Phase 5: Detect ambiguities
        for entry in entries:
            entry.ambiguity_markers = self._detect_ambiguities(entry)
        
        return entries
    
    def _find_section_id_for_anchor(self, anchor_idx: int) -> str:
        """Find the section ID of the section heading preceding this anchor."""
        for idx in range(anchor_idx, -1, -1):
            for role in self.roles_by_block.get(idx, []):
                if role.role_type == RoleType.SECTION_HEADING:
                    clean_text = role.text.lower().strip().replace(" ", "_")
                    return f"section_{clean_text}"
        return "section_default"

    def _find_entry_anchors(self) -> list[int]:
        """
        Phase 1: Find entry anchors (high-confidence roles).
        
        Anchors are blocks with:
        - ROLE_TITLE with confidence >= 0.6, OR
        - DATE_RANGE with confidence >= 0.85
        
        Returns: List of block indices
        """
        anchors = []
        
        for block_idx, roles in self.roles_by_block.items():
            for role in roles:
                # Strong title anchor
                if (role.role_type == RoleType.ROLE_TITLE and
                    role.confidence >= 0.6):
                    anchors.append(block_idx)
                    break
                
                # Strong date anchor
                if (role.role_type == RoleType.DATE_RANGE and
                    role.confidence >= 0.85):
                    anchors.append(block_idx)
                    break
        
        return sorted(anchors)
    
    def _score_block_continuation(
        self,
        candidate: Block,
        prev_block: Block,
        prev_prev_block: Block | None,
        state: ContinuationState,
    ) -> tuple[float, float, float, float, float, float]:
        """
        Score how likely a candidate block continues the current entry.
        
        Returns:
            tuple: (spacing_score, indentation_score, typography_score, content_score, streak_bonus, total_score)
        """
        spacing_score = 0.0
        indentation_score = 0.0
        typography_score = 0.0
        content_score = 0.0
        
        # 1. Spacing score (0.0 - 0.40)
        gap = candidate.bbox.y0 - prev_block.bbox.y1
        if gap <= 5.0:
            spacing_score = 0.40   # tight continuation
        elif gap <= 15.0:
            spacing_score = 0.35   # normal line spacing
        elif gap <= 30.0:
            spacing_score = 0.25   # paragraph spacing
        elif gap <= 50.0:
            spacing_score = 0.10   # wide but plausible
        
        # 2. Indentation score (0.0 - 0.30)
        x_delta = abs(candidate.bbox.x0 - state.last_x0)
        indent_from_anchor = candidate.bbox.x0 - state.anchor_x0
        
        if x_delta <= 3.0:
            indentation_score = 0.30   # same indent as previous
        elif 0 < indent_from_anchor <= 40:
            indentation_score = 0.25   # sub-indented (e.g. bullets under title)
        elif x_delta <= 15.0:
            indentation_score = 0.15   # slight shift
            
        # Recover from skip-one formatting shifts (prev-prev-block lookback)
        if prev_prev_block:
            pp_x_delta = abs(candidate.bbox.x0 - prev_prev_block.bbox.x0)
            if pp_x_delta <= 3.0 and x_delta > 10.0:
                indentation_score = max(indentation_score, 0.25)  # Recovery: matches N-2
        
        # 3. Typography score (0.0 - 0.15)
        from backend.core.entries.roles import get_block_font_size
        candidate_font = get_block_font_size(candidate)
        if candidate_font and state.last_font_size:
            if abs(candidate_font - state.last_font_size) <= 0.5:
                typography_score = 0.15  # same font size
            elif candidate_font < state.last_font_size:
                typography_score = 0.10  # smaller (content under heading)
        
        # 4. Content signal score (0.0 - 0.15)
        text = (candidate.text or "").strip()
        is_bullet = text.startswith(("•", "-", "*", "→", "●")) or bool(re.match(r"^\d+\.\s", text))
        if is_bullet:
            content_score = 0.15  # bullet marker
        elif text and text[0].islower():
            content_score = 0.10  # sentence continuation
        elif len(text) > 30:
            content_score = 0.05  # substantial content
            
        # 5. Streak bonuses from state
        streak_bonus = 0.0
        if state.bullet_chain_length >= 2:
            streak_bonus += min(0.30, state.bullet_chain_length * 0.15)
        if state.consistent_indent_streak >= 2:
            streak_bonus += min(0.20, state.consistent_indent_streak * 0.10)
        if state.consistent_font_streak >= 2:
            streak_bonus += min(0.10, state.consistent_font_streak * 0.05)
            
        total_score = min(1.0, spacing_score + indentation_score + typography_score + content_score + streak_bonus)
        return (spacing_score, indentation_score, typography_score, content_score, streak_bonus, total_score)

    def _get_gap_threshold(self, state: ContinuationState) -> float:
        """Compute dynamic gap veto threshold based on continuation state."""
        base = 50.0
        if state.bullet_chain_length >= 2:
            base += 10.0  # Bullet chains tolerate wider gaps
        if state.blocks_attached >= 3:
            base += 5.0   # Established entries tolerate slightly wider gaps
        return base

    def _extend_entry_from_anchor(
        self,
        anchor_idx: int,
        processed_blocks: set[int],
    ) -> SemanticEntryCandidate:
        """
        Phase 2: Extend entry boundaries from anchor.
        
        Algorithm:
        1. Collect anchor block + roles
        2. Initialize ContinuationState
        3. Extend downward scoring and applying continuation momentum
        4. Track structural streaks and dynamic vetoes
        
        Returns: SemanticEntryCandidate with collected roles and trace
        """
        entry_roles = {
            "organization_roles": [],
            "role_title_roles": [],
            "date_range_roles": [],
            "location_roles": [],  # Not detected in Week 1, placeholder
            "bullet_roles": [],
        }
        
        block_ownership = {}
        anchor_block = self.blocks[anchor_idx]
        
        # Collect anchor roles
        anchor_confidence = 0.5
        for role in self.roles_by_block.get(anchor_idx, []):
            entry_roles[self._role_type_to_key(role.role_type)].append(role)
            block_ownership[str(anchor_idx)] = role.confidence
            anchor_confidence = max(anchor_confidence, role.confidence)
        
        # Initialize ContinuationState
        from backend.core.entries.roles import get_block_font_size
        anchor_font = get_block_font_size(anchor_block)
        state = ContinuationState(
            running_confidence=anchor_confidence,
            blocks_attached=1,
            anchor_x0=anchor_block.bbox.x0,
            last_x0=anchor_block.bbox.x0,
            last_font_size=anchor_font,
        )
        
        # Extend downward
        current_block = anchor_block
        current_idx = anchor_idx
        block_traces = []
        termination_reason = "END_OF_BLOCKS"
        
        while current_idx + 1 < len(self.blocks):
            next_idx = current_idx + 1
            
            # Skip already processed
            if next_idx in processed_blocks:
                termination_reason = "PROCESSED_BLOCKS_LIMIT"
                break
            
            next_block = self.blocks[next_idx]
            
            # Check NEXT_ANCHOR veto
            is_next_anchor = False
            next_roles = self.roles_by_block.get(next_idx, [])
            for r in next_roles:
                if (r.role_type == RoleType.ROLE_TITLE and r.confidence >= 0.6) or \
                   (r.role_type == RoleType.DATE_RANGE and r.confidence >= 0.85):
                    is_next_anchor = True
                    break
                    
            if is_next_anchor:
                text_preview = (next_block.text or "")[:60]
                block_traces.append(BlockContinuationTrace(
                    block_index=next_idx,
                    block_text_preview=text_preview,
                    spacing_score=0.0,
                    indentation_score=0.0,
                    typography_score=0.0,
                    content_signal_score=0.0,
                    streak_bonus=0.0,
                    total_block_score=0.0,
                    running_confidence_before=state.running_confidence,
                    running_confidence_after=state.running_confidence,
                    bullet_chain_length=state.bullet_chain_length,
                    indent_streak=state.consistent_indent_streak,
                    attached=False,
                    reject_reason="VETO_NEXT_ANCHOR",
                    veto_signal="NEXT_ANCHOR"
                ))
                termination_reason = "VETO_NEXT_ANCHOR"
                break
            
            # Check veto rules with dynamic spacing thresholds
            gap_threshold = self._get_gap_threshold(state)
            veto = check_veto_rules(next_block, current_block, self.blocks, next_idx, custom_gap_threshold=gap_threshold)
            if veto and veto.severity == "hard":
                text_preview = (next_block.text or "")[:60]
                block_traces.append(BlockContinuationTrace(
                    block_index=next_idx,
                    block_text_preview=text_preview,
                    spacing_score=0.0,
                    indentation_score=0.0,
                    typography_score=0.0,
                    content_signal_score=0.0,
                    streak_bonus=0.0,
                    total_block_score=0.0,
                    running_confidence_before=state.running_confidence,
                    running_confidence_after=state.running_confidence,
                    bullet_chain_length=state.bullet_chain_length,
                    indent_streak=state.consistent_indent_streak,
                    attached=False,
                    reject_reason=f"VETO_{veto.rule_name}",
                    veto_signal=veto.rule_name
                ))
                termination_reason = f"VETO_{veto.rule_name}"
                break
            
            # Check max height
            total_height = next_block.bbox.y1 - anchor_block.bbox.y0
            if total_height > MAX_ENTRY_HEIGHT:
                text_preview = (next_block.text or "")[:60]
                block_traces.append(BlockContinuationTrace(
                    block_index=next_idx,
                    block_text_preview=text_preview,
                    spacing_score=0.0,
                    indentation_score=0.0,
                    typography_score=0.0,
                    content_signal_score=0.0,
                    streak_bonus=0.0,
                    total_block_score=0.0,
                    running_confidence_before=state.running_confidence,
                    running_confidence_after=state.running_confidence,
                    bullet_chain_length=state.bullet_chain_length,
                    indent_streak=state.consistent_indent_streak,
                    attached=False,
                    reject_reason="MAX_HEIGHT_EXCEEDED"
                ))
                termination_reason = "MAX_HEIGHT_EXCEEDED"
                break
            
            # Score block continuation
            prev_prev_block = self.blocks[current_idx - 1] if current_idx > 0 else None
            spacing_s, indent_s, typo_s, content_s, streak_b, block_score = self._score_block_continuation(
                next_block, current_block, prev_prev_block, state
            )
            
            # Update running confidence via EMA
            running_confidence_before = state.running_confidence
            state.running_confidence = 0.3 * block_score + 0.7 * state.running_confidence
            
            if state.running_confidence > 0.25:
                # Attached successfully!
                block_ownership[str(next_idx)] = max(0.15, block_score)
                
                # Store detected role candidates
                roles_found = self.roles_by_block.get(next_idx, [])
                for role in roles_found:
                    role_key = self._role_type_to_key(role.role_type)
                    if role_key in entry_roles:
                        entry_roles[role_key].append(role)
                
                # Record attachment trace
                text_preview = (next_block.text or "")[:60]
                block_traces.append(BlockContinuationTrace(
                    block_index=next_idx,
                    block_text_preview=text_preview,
                    spacing_score=spacing_s,
                    indentation_score=indent_s,
                    typography_score=typo_s,
                    content_signal_score=content_s,
                    streak_bonus=streak_b,
                    total_block_score=block_score,
                    running_confidence_before=running_confidence_before,
                    running_confidence_after=state.running_confidence,
                    bullet_chain_length=state.bullet_chain_length,
                    indent_streak=state.consistent_indent_streak,
                    attached=True
                ))
                
                # Update streaks and state
                state.blocks_attached += 1
                
                # Update bullet chain
                text = (next_block.text or "").strip()
                is_bullet = text.startswith(("•", "-", "*", "→", "●")) or bool(re.match(r"^\d+\.\s", text))
                if is_bullet:
                    state.bullet_chain_length += 1
                else:
                    state.bullet_chain_length = 0
                
                # Update indentation streak
                x_delta = abs(next_block.bbox.x0 - state.last_x0)
                if x_delta <= 3.0:
                    state.consistent_indent_streak += 1
                else:
                    state.consistent_indent_streak = 0
                state.last_x0 = next_block.bbox.x0
                
                # Update typography font streak
                next_font = get_block_font_size(next_block)
                if next_font and state.last_font_size and abs(next_font - state.last_font_size) <= 0.5:
                    state.consistent_font_streak += 1
                else:
                    state.consistent_font_streak = 0
                if next_font is not None:
                    state.last_font_size = next_font
                
                state.total_height = total_height
                current_block = next_block
                current_idx = next_idx
            else:
                # Momentum exhausted
                text_preview = (next_block.text or "")[:60]
                block_traces.append(BlockContinuationTrace(
                    block_index=next_idx,
                    block_text_preview=text_preview,
                    spacing_score=spacing_s,
                    indentation_score=indent_s,
                    typography_score=typo_s,
                    content_signal_score=content_s,
                    streak_bonus=streak_b,
                    total_block_score=block_score,
                    running_confidence_before=running_confidence_before,
                    running_confidence_after=state.running_confidence,
                    bullet_chain_length=state.bullet_chain_length,
                    indent_streak=state.consistent_indent_streak,
                    attached=False,
                    reject_reason="MOMENTUM_EXHAUSTED"
                ))
                termination_reason = "MOMENTUM_EXHAUSTED"
                break
        
        # Calculate average confidence across all blocks
        avg_confidence = sum(block_ownership.values()) / len(block_ownership) if block_ownership else 0.5
        
        # Build EntryExtensionTrace
        anchor_roles = self.roles_by_block.get(anchor_idx, [])
        anchor_conf = anchor_roles[0].confidence if anchor_roles else 0.5
        anchor_text = anchor_block.text or ""
        
        extension_trace = EntryExtensionTrace(
            anchor_block_index=anchor_idx,
            anchor_text=anchor_text[:60],
            anchor_confidence=anchor_conf,
            block_traces=block_traces,
            final_block_count=state.blocks_attached,
            final_running_confidence=state.running_confidence,
            termination_reason=termination_reason
        )
        
        # Build entry with trace
        entry = SemanticEntryCandidate(
            entry_id=f"entry_{anchor_idx}",
            section_id=self._find_section_id_for_anchor(anchor_idx),
            start_block_index=anchor_idx,
            end_block_index=current_idx,
            organization_roles=entry_roles["organization_roles"],
            role_title_roles=entry_roles["role_title_roles"],
            date_range_roles=entry_roles["date_range_roles"],
            location_roles=entry_roles["location_roles"],
            bullet_roles=entry_roles["bullet_roles"],
            block_ownership=block_ownership,
            overall_confidence=avg_confidence,
            boundary_confidence=0.0,  # Set in Phase 4
            coherence_score=0.0,  # Set in Phase 3
            coherence_signals={},
            ambiguity_markers=[],  # Set in Phase 5
            extension_trace=extension_trace
        )
        
        return entry
    
    def _score_boundary(self, entry: SemanticEntryCandidate) -> float:
        """
        Phase 4: Score entry boundary confidence.
        
        Formula: 0.35×start_score + 0.35×end_score + 0.30×coherence
        
        Start score: confidence of first role
        End score: confidence of last role
        Coherence: internal consistency (all roles present)
        """
        
        if not entry.block_ownership:
            return 0.0
        
        # Get first and last block confidences
        # Keys are now strings due to string conversion
        block_indices = sorted([int(k) for k in entry.block_ownership.keys()])
        start_conf = entry.block_ownership[str(block_indices[0])]
        end_conf = entry.block_ownership[str(block_indices[-1])]
        
        # Coherence: check if all metadata present
        has_title = len(entry.role_title_roles) > 0
        has_date = len(entry.date_range_roles) > 0
        has_org = len(entry.organization_roles) > 0
        
        metadata_signals = sum([has_title, has_date, has_org])
        coherence = metadata_signals / 3.0
        
        # Weighted formula
        boundary_score = (
            0.35 * start_conf +
            0.35 * end_conf +
            0.30 * coherence
        )
        
        return min(1.0, boundary_score)
    
    def _detect_ambiguities(self, entry: SemanticEntryCandidate) -> list[str]:
        """
        Phase 5: Detect ambiguity markers and warnings.
        
        Markers:
        - LOW_CONFIDENCE if overall < 0.5
        - NO_METADATA if missing org/title/date
        - MIXED_TYPES if entry has unrelated role types
        - WEAK_BULLETS if only 1 bullet
        """
        
        markers = []
        
        # Low confidence
        if entry.overall_confidence < 0.5:
            markers.append("LOW_CONFIDENCE")
        
        # Missing metadata
        if not entry.organization_roles:
            markers.append("NO_ORGANIZATION")
        if not entry.role_title_roles:
            markers.append("NO_TITLE")
        if not entry.date_range_roles:
            markers.append("NO_DATES")
        
        # Weak bullets
        if len(entry.bullet_roles) <= 1:
            markers.append("WEAK_BULLETS")
        
        return markers
    
    def _role_type_to_key(self, role_type: RoleType) -> str:
        """Map RoleType to entry field name."""
        type_map = {
            RoleType.ORGANIZATION: "organization_roles",
            RoleType.ROLE_TITLE: "role_title_roles",
            RoleType.DATE_RANGE: "date_range_roles",
            RoleType.LOCATION: "location_roles",
            RoleType.BULLET: "bullet_roles",
        }
        return type_map.get(role_type, "bullet_roles")
