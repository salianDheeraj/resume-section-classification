from __future__ import annotations

import re
import uuid
import logging
from uuid import UUID
from pydantic import BaseModel, Field, ConfigDict
from backend.semantic.models.evidence import EvidenceSpan
from backend.core.entries.assembly import ContinuationState, VetoSignal
from backend.core.entries.roles import RoleType
from backend.semantic.reconstruction.micro_boundary import MicroBoundaryLayer, integrate_micro_boundary_into_continuation

logger = logging.getLogger(__name__)

class CandidateEntryGroup(BaseModel):
    """
    Temporary grouping of EvidenceSpans assembled via continuation momentum.
    """
    model_config = ConfigDict(extra="ignore", validate_assignment=True)

    group_id: UUID = Field(default_factory=uuid.uuid4)
    anchor_span_id: UUID
    span_ids: list[UUID] = Field(default_factory=list)
    page_index: int
    running_confidence: float = 0.0
    trace: dict = Field(default_factory=dict)

class ContinuationReconstructor:
    """
    Stateful engine that reconstructs sequential continuation groups from EvidenceSpans.
    Applies custom veto rules, EMA momentum, and column-aware horizontal projection checks.
    """

    @classmethod
    def reconstruct_groups(
        cls, 
        spans: list[EvidenceSpan], 
        roles_by_span_id: dict[UUID, list[any]] = None,
        context: ContainmentRuntimeContext = None
    ) -> list[CandidateEntryGroup]:
        """
        Groups EvidenceSpans into CandidateEntryGroups using a stateful momentum walk.
        """
        if not spans:
            return []

        # 1. Detect anchors
        # Anchors are spans containing either a ROLE_TITLE or DATE_RANGE role
        anchors: list[int] = []
        roles_by_span_id = roles_by_span_id or {}
        
        for idx, span in enumerate(spans):
            roles = roles_by_span_id.get(span.id, [])
            for role in roles:
                role_type_str = str(getattr(role, "role_type", ""))
                # Treat "RoleType.ROLE_TITLE", "ROLE_TITLE" or matching type
                if "ROLE_TITLE" in role_type_str and getattr(role, "confidence", 0.0) >= 0.6:
                    anchors.append(idx)
                    break
                if "DATE_RANGE" in role_type_str and getattr(role, "confidence", 0.0) >= 0.85:
                    anchors.append(idx)
                    break

        if not anchors and spans:
            anchors.append(0)

        # Instantiate the Visual Containment runtime context if not precomputed
        if context is None:
            from backend.semantic.containment.containment_runtime import ContainmentRuntimeContext
            context = ContainmentRuntimeContext(spans)

        groups: list[CandidateEntryGroup] = []
        processed_span_indices: set[int] = set()

        for anchor_idx in sorted(anchors):
            if anchor_idx in processed_span_indices:
                continue

            group = cls._extend_from_anchor(
                anchor_idx, 
                spans, 
                roles_by_span_id, 
                processed_span_indices,
                context
            )
            groups.append(group)
            
        return groups

    @classmethod
    def _extend_from_anchor(
        cls, 
        anchor_idx: int, 
        spans: list[EvidenceSpan], 
        roles_by_span_id: dict[UUID, list[any]], 
        processed_indices: set[int],
        context: ContainmentRuntimeContext = None
    ) -> CandidateEntryGroup:
        anchor_span = spans[anchor_idx]
        processed_indices.add(anchor_idx)
        
        span_ids = [anchor_span.id]
        
        # Initialize continuation state
        last_font = anchor_span.provenance.get("font_size", 10.0)
        state = ContinuationState(
            running_confidence=0.85,
            blocks_attached=1,
            anchor_x0=anchor_span.bbox.x0,
            last_x0=anchor_span.bbox.x0,
            last_font_size=last_font,
        )

        # MICRO-BOUNDARY LAYER: Instantiate for this anchor group
        # Tracks local spacing rhythm, weak transitions, and adaptive decay
        micro_boundary = MicroBoundaryLayer()

        current_idx = anchor_idx
        block_traces = []

        while current_idx + 1 < len(spans):
            next_idx = current_idx + 1
            if next_idx in processed_indices:
                break
                
            next_span = spans[next_idx]

            # 1. NEXT_ANCHOR check
            is_next_anchor = False
            next_roles = roles_by_span_id.get(next_span.id, [])
            for r in next_roles:
                r_type = str(getattr(r, "role_type", ""))
                if ("ROLE_TITLE" in r_type and getattr(r, "confidence", 0.0) >= 0.6) or \
                   ("DATE_RANGE" in r_type and getattr(r, "confidence", 0.0) >= 0.85):
                    is_next_anchor = True
                    break
            if is_next_anchor:
                break

            # 2. Dynamic spacing veto check
            gap = next_span.bbox.y0 - spans[current_idx].bbox.y1
            gap_threshold = 50.0
            if state.bullet_chain_length >= 2:
                gap_threshold += 10.0
            if state.blocks_attached >= 3:
                gap_threshold += 5.0
                
            if gap > gap_threshold:
                break

            # 3. Page boundary check
            if next_span.bbox.y0 < spans[current_idx].bbox.y0 - 100:
                break

            # 4. Horizontal Column Boundary shift check
            x_shift = abs(next_span.bbox.x0 - spans[current_idx].bbox.x0)
            if x_shift > 100.0:
                text_next = (next_span.text or "").strip()
                is_date = bool(re.search(r"\b(19|20)\d{2}\b|\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\b", text_next, re.IGNORECASE)) or len(text_next) < 15
                if not is_date:
                    break

            # 5. COLUMN-AWARE HORIZONTAL PROJECTION VERIFICATION (AUDIT SAFETY RAIL)
            # Check if next_span vertically overlaps with current_span but resides in a separate horizontal column
            prev_span = spans[current_idx]
            overlap_y = min(prev_span.bbox.y1, next_span.bbox.y1) - max(prev_span.bbox.y0, next_span.bbox.y0)
            
            if overlap_y > 3.0:  # Spans run in parallel vertically on the page
                # If they do not overlap horizontally, they represent separate columns
                overlap_x = min(prev_span.bbox.x1, next_span.bbox.x1) - max(prev_span.bbox.x0, next_span.bbox.x0)
                if overlap_x <= 0.0:
                    # Parallel columns veto!
                    # BUT if the next span looks like a floating date or timeline tag, we do NOT hard-veto it
                    text_next = (next_span.text or "").strip()
                    is_date = bool(re.search(r"\b(19|20)\d{2}\b|\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\b", text_next, re.IGNORECASE)) or len(text_next) < 15
                    if not is_date:
                        break

            # 6. Continuation Scoring (Spacing + Indentation + Typography + Content)
            spacing_score = 0.0
            if gap <= 5.0:
                spacing_score = 0.40
            elif gap <= 15.0:
                spacing_score = 0.35
            elif gap <= 30.0:
                spacing_score = 0.25
            elif gap <= 50.0:
                spacing_score = 0.10

            indentation_score = 0.0
            x_delta = abs(next_span.bbox.x0 - state.last_x0)
            indent_from_anchor = next_span.bbox.x0 - state.anchor_x0
            
            if x_delta <= 3.0:
                indentation_score = 0.30
            elif 0 < indent_from_anchor <= 40:
                indentation_score = 0.25
            elif x_delta <= 15.0:
                indentation_score = 0.15

            typography_score = 0.0
            next_font = next_span.provenance.get("font_size")
            if next_font is not None and state.last_font_size is not None:
                if abs(next_font - state.last_font_size) <= 0.5:
                    typography_score = 0.15
                elif next_font < state.last_font_size:
                    typography_score = 0.10

            content_score = 0.0
            text = (next_span.text or "").strip()
            is_bullet = text.startswith(("•", "-", "*", "→", "●")) or bool(re.match(r"^\d+\s", text))
            if is_bullet:
                content_score = 0.15
            elif text and text[0].islower():
                content_score = 0.10

            streak_bonus = 0.0
            if state.bullet_chain_length >= 2:
                streak_bonus += min(0.30, state.bullet_chain_length * 0.15)
            if state.consistent_indent_streak >= 2:
                streak_bonus += min(0.20, state.consistent_indent_streak * 0.10)

            block_score = min(1.0, spacing_score + indentation_score + typography_score + content_score + streak_bonus)
            
            # 7. Apply visual containment penalties and momentum decay (Phase 14)
            penalty = 0.0
            g_penalty = 0.0
            if context:
                penalty = context.get_transition_penalty(spans[current_idx], next_span)
                from backend.semantic.containment.containment_penalties import ContainmentPenaltyEngine
                g_penalty = ContainmentPenaltyEngine.calculate_graphic_penalty(spans[current_idx], next_span, context.containment_graphics)
            else:
                from backend.semantic.containment.containment_runtime import ContainmentRuntimeContext
                fallback_context = ContainmentRuntimeContext(spans)
                penalty = fallback_context.get_transition_penalty(spans[current_idx], next_span)
                from backend.semantic.containment.containment_penalties import ContainmentPenaltyEngine
                g_penalty = ContainmentPenaltyEngine.calculate_graphic_penalty(spans[current_idx], next_span, fallback_context.containment_graphics)
                context = fallback_context
                
            if penalty > 0.0 and context is not None:
                context.penalty_crossings.append({
                    "span_a": spans[current_idx],
                    "span_b": next_span,
                    "penalty": penalty
                })
                
            local_decay_factor = 1.0
            if g_penalty > 0.0:
                g_confidence = min(1.0, g_penalty / 0.70)
                # Apply local visual boundary decay on momentum (without mutating history permanently)
                # Reduce dampening by 60% for dates to let them survive
                local_decay_factor = (1.0 - 0.65 * g_confidence) if not is_date else (1.0 - 0.25 * g_confidence)

            # MICRO-BOUNDARY LAYER: Integrated progression momentum decay + micro-friction
            # Combines cluster growth + weak transition accumulation for adaptive decay
            adjusted_confidence, adaptive_decay_factor, micro_obs = integrate_micro_boundary_into_continuation(
                current_idx=current_idx,
                next_idx=next_idx,
                spans=spans,
                current_span=spans[current_idx],
                next_span=next_span,
                block_score=block_score,
                step_confidence=0.3 * (max(0.0, block_score - penalty)) + 0.7 * (state.running_confidence * local_decay_factor),
                gap=gap,
                blocks_attached=state.blocks_attached,
                micro_boundary=micro_boundary,
            )
            
            # Use adaptive decay from MicroBoundary (incorporates weak transitions + cluster growth)
            decay_factor = adaptive_decay_factor
            refined_score = max(0.0, block_score - penalty) * decay_factor
            
            # Local evaluation confidence incorporating local momentum decay
            effective_momentum = state.running_confidence * local_decay_factor
            step_confidence = adjusted_confidence

            if step_confidence > 0.25:
                # Accept and attach
                span_ids.append(next_span.id)
                processed_indices.add(next_idx)
                
                # Standard EMA Update using un-poisoned history
                state.running_confidence = 0.3 * refined_score + 0.7 * state.running_confidence
                
                # Update streaks
                state.blocks_attached += 1
                if is_bullet:
                    state.bullet_chain_length += 1
                else:
                    state.bullet_chain_length = 0

                if x_delta <= 3.0:
                    state.consistent_indent_streak += 1
                else:
                    state.consistent_indent_streak = 0
                state.last_x0 = next_span.bbox.x0

                if next_font and state.last_font_size and abs(next_font - state.last_font_size) <= 0.5:
                    state.consistent_font_streak += 1
                else:
                    state.consistent_font_streak = 0
                if next_font is not None:
                    state.last_font_size = next_font

                current_idx = next_idx
            else:
                break

        return CandidateEntryGroup(
            anchor_span_id=anchor_span.id,
            span_ids=span_ids,
            page_index=anchor_span.page,
            running_confidence=state.running_confidence,
            trace={
                "blocks_attached": state.blocks_attached,
                "termination_reason": "MOMENTUM_OR_VETO"
            }
        )
