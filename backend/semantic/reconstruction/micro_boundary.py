"""
MicroBoundary Layer for ContinuationReconstructor.

Implements localized continuation physics directly inside the momentum walk
to naturally weaken weak continuation while preserving strong local continuity.

Key features:
1. Progressive Momentum Decay - decays based on cluster growth + weak transition accumulation
2. Localized Adaptive Micro-Gap Detection - detects gaps in local spacing rhythm
3. Progressive Micro-Friction - accumulates penalties without hard termination
4. Locality-Preserved - all logic local, bounded, neighborhood-based

DO NOT introduce recursive topology, global reasoning, or ownership propagation.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Optional
from statistics import median, stdev

from backend.semantic.models.evidence import EvidenceSpan

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class LocalLineSpacingProfile:
    """Profile of local line spacing rhythm within a cluster."""
    
    recent_gaps: list[float] = field(default_factory=list)
    max_lookback: int = 8  # Only track recent gaps (avoid global context)
    
    def add_gap(self, gap: float):
        """Add observed gap to profile, maintaining bounded window."""
        self.recent_gaps.append(gap)
        # Keep only recent gaps to preserve locality
        if len(self.recent_gaps) > self.max_lookback:
            self.recent_gaps.pop(0)
    
    def dominant_spacing(self) -> Optional[float]:
        """
        Estimate dominant local line spacing rhythm.
        
        Returns median of recent gaps if available, None otherwise.
        """
        if not self.recent_gaps:
            return None
        if len(self.recent_gaps) == 1:
            return self.recent_gaps[0]
        return median(self.recent_gaps)
    
    def spacing_variance(self) -> Optional[float]:
        """
        Estimate local spacing variance.
        
        High variance indicates mixed content (bullets, nested items).
        Low variance indicates uniform spacing (continuation).
        """
        if len(self.recent_gaps) < 2:
            return None
        try:
            return stdev(self.recent_gaps)
        except (ValueError, ZeroDivisionError):
            return None


@dataclass(slots=True)
class MicroBoundaryState:
    """
    Tracks micro-boundary conditions during momentum walk.
    
    Accumulates weak transitions to trigger micro-friction.
    Detects gaps that exceed local rhythm.
    """
    
    weak_transition_count: int = 0
    micro_friction_applied: int = 0
    last_gap: Optional[float] = None
    spacing_profile: LocalLineSpacingProfile = field(default_factory=LocalLineSpacingProfile)
    
    # Configurable parameters (set by MicroBoundaryLayer)
    weak_transition_decay: float = 0.06  # Penalty per weak transition
    gap_multiplier: float = 1.8  # Gap threshold multiplier vs local spacing
    
    def reset_streak(self):
        """Reset weak transition count (e.g., on strong continuation)."""
        self.weak_transition_count = 0
    
    def record_weak_transition(self):
        """Record a weak transition to accumulate micro-friction."""
        self.weak_transition_count += 1
        logger.debug(f"[MicroBoundary] Weak transition recorded: count={self.weak_transition_count}")
    
    def detect_micro_gap(self, current_gap: float) -> bool:
        """
        Detect if gap exceeds local spacing rhythm.
        
        Returns True if gap is a micro-boundary candidate.
        """
        dominant = self.spacing_profile.dominant_spacing()
        
        if dominant is None:
            # No profile yet, accept the gap
            return False
        
        # Gap exceeds local rhythm * multiplier?
        threshold = dominant * self.gap_multiplier
        exceeds = current_gap > threshold
        
        if exceeds:
            logger.debug(
                f"[MicroBoundary] Micro-gap detected: gap={current_gap:.1f} "
                f"vs threshold={threshold:.1f} (dominant={dominant:.1f} * {self.gap_multiplier})"
            )
        
        return exceeds
    
    def calculate_decay_factor(self, blocks_attached: int) -> float:
        """
        Calculate momentum decay factor using cluster growth + weak transition accumulation.
        
        Formula:
            decay = max(
                0.15,
                1.0 - (
                    blocks_attached * growth_decay
                    + weak_transition_count * weak_transition_decay
                )
            )
        
        Decay strengthens as:
        - Cluster grows (more blocks attached)
        - Weak transitions accumulate (low-confidence spans)
        
        Strong local continuity survives (high span score).
        Weak continuation naturally weakens over time.
        """
        growth_decay = 0.12  # Increased from 0.08 for faster cluster-size penalty
        
        raw_decay = (
            blocks_attached * growth_decay +
            self.weak_transition_count * self.weak_transition_decay
        )
        
        decay_factor = max(0.15, 1.0 - raw_decay)
        
        logger.debug(
            f"[MicroBoundary] Decay factor: {decay_factor:.3f} "
            f"(blocks={blocks_attached}, weak={self.weak_transition_count}, "
            f"raw_decay={raw_decay:.3f})"
        )
        
        return decay_factor


class MicroBoundaryLayer:
    """
    Localized continuation physics layer for ContinuationReconstructor.
    
    Inserted directly into the momentum walk to:
    1. Track local spacing rhythm
    2. Detect micro-gaps based on local rhythm
    3. Accumulate weak transitions
    4. Apply progressive micro-friction
    5. Calculate adaptive decay
    
    All logic is local, deterministic, and preserves strong continuity.
    """
    
    def __init__(self):
        self.state = MicroBoundaryState()
    
    def observe_transition(
        self,
        current_span: EvidenceSpan,
        next_span: EvidenceSpan,
        block_score: float,
        spacing_gap: float,
        step_confidence: float = None,
    ) -> dict:
        """
        Observe a potential transition and update micro-boundary state.
        
        Returns dict with:
        - is_weak: bool - True if transition shows weak continuity signals
        - micro_gap_detected: bool - True if gap exceeds local rhythm
        - decay_hint: float - Suggested decay factor reduction (0.0-1.0)
        - spacing_profile_updated: bool - Whether profile was updated
        """
        
        results = {
            "is_weak": False,
            "micro_gap_detected": False,
            "decay_hint": 0.0,
            "spacing_profile_updated": False,
        }
        
        # 1. Update spacing profile (record observed gap)
        self.state.spacing_profile.add_gap(spacing_gap)
        results["spacing_profile_updated"] = True
        self.state.last_gap = spacing_gap
        
        # 2. Detect weak transition signals using progressive thresholds
        # Use step_confidence if available (better signal than block_score alone)
        confidence_signal = step_confidence if step_confidence is not None else block_score
        
        if confidence_signal < 0.35:
            # Very weak signal - record immediately
            self.state.record_weak_transition()
            results["is_weak"] = True
            logger.debug(f"[MicroBoundary] Very weak signal: confidence={confidence_signal:.3f}")
        elif 0.35 <= confidence_signal < 0.60:
            # Medium confidence - gradually accumulate weakness
            # This represents routine continuation that should decay as cluster grows
            self.state.record_weak_transition()
            results["is_weak"] = True
            logger.debug(f"[MicroBoundary] Medium-weak signal: confidence={confidence_signal:.3f}")
        else:
            # Strong continuity resets weak counter
            self.state.reset_streak()
        
        # 3. Detect micro-gap based on local rhythm
        micro_gap = self.state.detect_micro_gap(spacing_gap)
        if micro_gap:
            results["micro_gap_detected"] = True
            # Apply mild micro-friction hint (0.05-0.15 depending on gap magnitude)
            dominant = self.state.spacing_profile.dominant_spacing()
            if dominant:
                excess_ratio = spacing_gap / dominant - self.state.gap_multiplier
                decay_hint = min(0.15, max(0.05, excess_ratio * 0.1))
                results["decay_hint"] = decay_hint
                logger.debug(f"[MicroBoundary] Micro-friction hint: {decay_hint:.3f}")
        
        return results
    
    def calculate_adaptive_decay(self, blocks_attached: int) -> float:
        """
        Calculate adaptive momentum decay for current cluster state.
        
        Incorporates:
        - Cluster growth (blocks_attached)
        - Weak transition accumulation
        
        Returns decay factor (0.15 - 1.0).
        """
        return self.state.calculate_decay_factor(blocks_attached)
    
    def apply_micro_friction(
        self,
        step_confidence: float,
        decay_hint: float = 0.0,
    ) -> float:
        """
        Apply progressive micro-friction to step confidence.
        
        Weakens continuation without hard termination.
        
        Args:
            step_confidence: Base step confidence (0.0-1.0)
            decay_hint: Additional decay from micro-gaps (0.0-1.0)
        
        Returns:
            Adjusted confidence (0.0-1.0)
        """
        # Base micro-friction from weak transition count
        weak_friction = self.state.weak_transition_count * 0.08
        
        # Combined friction
        total_friction = weak_friction + decay_hint
        
        adjusted_confidence = max(0.0, step_confidence - total_friction)
        
        if total_friction > 0.01:
            logger.debug(
                f"[MicroBoundary] Micro-friction applied: "
                f"{step_confidence:.3f} -> {adjusted_confidence:.3f} "
                f"(weak_friction={weak_friction:.3f}, gap_hint={decay_hint:.3f})"
            )
        
        return adjusted_confidence
    
    def reset_for_new_group(self):
        """Reset state when starting a new group."""
        self.state = MicroBoundaryState()
        logger.debug("[MicroBoundary] State reset for new group")


def integrate_micro_boundary_into_continuation(
    current_idx: int,
    next_idx: int,
    spans: list[EvidenceSpan],
    current_span: EvidenceSpan,
    next_span: EvidenceSpan,
    block_score: float,
    step_confidence: float,
    gap: float,
    blocks_attached: int,
    micro_boundary: MicroBoundaryLayer,
) -> tuple[float, float, dict]:
    """
    Integration point for MicroBoundary into continuation walk.
    
    This function encapsulates how MicroBoundary modifies the
    continuation scoring without changing the core architecture.
    
    Args:
        current_idx, next_idx: Span indices
        spans: All spans
        current_span, next_span: Current transition pair
        block_score: Base block continuity score
        step_confidence: Base step confidence
        gap: Vertical gap between spans
        blocks_attached: Count of blocks in current cluster
        micro_boundary: MicroBoundaryLayer instance
    
    Returns:
        Tuple of (adjusted_step_confidence, adjusted_decay_factor, observation_dict)
    """
    
    # Observe the transition
    observation = micro_boundary.observe_transition(
        current_span,
        next_span,
        block_score,
        gap,
        step_confidence,  # Pass step_confidence for progressive weak detection
    )
    
    # Get adaptive decay
    adaptive_decay = micro_boundary.calculate_adaptive_decay(blocks_attached)
    
    # Apply micro-friction to step confidence
    decay_hint = observation.get("decay_hint", 0.0)
    adjusted_confidence = micro_boundary.apply_micro_friction(
        step_confidence,
        decay_hint,
    )
    
    return adjusted_confidence, adaptive_decay, observation


__all__ = [
    "LocalLineSpacingProfile",
    "MicroBoundaryState",
    "MicroBoundaryLayer",
    "integrate_micro_boundary_into_continuation",
]
