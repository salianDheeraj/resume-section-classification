# Semantic Section Transition Improvements

## Overview

This document describes improvements to the section ownership and transition behavior in the resume parser. The changes address the problem where sections become "sticky" - continuing to consume unrelated content across multiple section headings.

## Problem Statement

### Current Behavior

When parsing resumes, sections sometimes fail to reset ownership when new section headings appear. Example sequence:

```
PROJECTS section content
[lots of content]
CO-CURRICULAR ACTIVITIES ← Should start new section, but doesn't
[content gets added to PROJECTS]
PERSONAL DETAILS ← Should start new section, but doesn't
[content still in PROJECTS]
```

Result: Massive monolithic "PROJECTS" section containing Co-Curricular Activities and Personal Details content.

### Root Cause

The ownership reset mechanism relies on `is_strong_section_anchor()` function with strict criteria:
- Score ≥ 0.85 (high confidence), OR
- EXACT_MATCH with visual support (FONT_CUE OR STRUCTURAL_ISOLATION)
- Must be ≤ 5 words
- Not below 80% of page height

Many legitimate section headings fail these strict tests because:
- Heuristic scoring caps at 0.84 (just below threshold)
- Visual signals (FONT_CUE, STRUCTURAL_ISOLATION) might be weak or missing
- Positioning at certain page locations disqualifies them
- Some headings are exact matches but lack secondary signals

## Solution

### Two-Tier Ownership Reset Strategy

Instead of single strict threshold, use layered approach:

```
if is_strong_section_anchor(heading):
    ✓ Reset ownership (high confidence)
else if is_aggressive_section_boundary(heading):
    ✓ Reset ownership (weaker confidence, but still likely section start)
else:
    ✗ Keep current ownership (inherit from previous section)
```

### 1. Aggressive Section Boundary Detection

**File**: `backend/core/ownership/reset_strategy.py`

**Function**: `is_aggressive_section_boundary(heading, block, page) -> bool`

**Criteria** (any of):
- LEXICAL_MATCH (exact match to known heading) + not at page bottom
- Score ≥ 0.75 + visual signal (FONT_CUE or STRUCTURAL_ISOLATION) + y < 85%
- Score ≥ 0.70 + EXACT_MATCH + any visual signal
- EXACT_MATCH + very short (≤4 words) + good isolation + y < 80%

**Purpose**: Catch heading-like content that doesn't meet "strong" criteria but still looks like a section start.

**Benefit**: Reduces false ownership persistence while maintaining false positive constraints.

### 2. Position-Based Reset Hints

**Function**: `should_reset_ownership_for_position(heading, block, page, previous_owner, spacing_to_previous_content_px) -> bool`

**Triggers**:
- Heading at page top (y < 15% of page height)
- Large spacing gap before heading (> 30px) + score > 0.60
- Multiple line breaks separating from previous content

**Purpose**: Use layout cues to detect section transitions even when textual signals are weak.

**Benefit**: Catches resumes with unusual heading styling or minimal visual emphasis.

### 3. Instrumentation & Debug Output

**Environment variable**: `SEMFUSION_DEBUG_TRANSITIONS=1`

When enabled, logs detailed decision reasoning:

```
[ANCHOR] "PROJECTS": STRONG ✓ (Score 0.88, 1 words, y=25.3%)
[ANCHOR] "CO-CURRICULAR ACTIVITIES": Weak but QUALIFIED (aggressive reset)
▶ OWNERSHIP TRANSITION at order=42
  From: PROJECTS
  To:   CO-CURRICULAR ACTIVITIES
  Score: 0.72
```

**Script**: `scripts/debug_transitions.py <resume_path>`

Runs full pipeline with debug output, showing:
- Candidate headings detected
- Strong anchor decisions
- Aggressive boundary decisions  
- Ownership transitions

## Implementation Details

### File Modifications

1. **backend/core/headings/pipeline.py**
   - Modified `is_strong_section_anchor()`
   - Added debug output (stderr with flush)
   - Made debug parameter available

2. **backend/core/ownership/pipeline.py**
   - Added import of `is_aggressive_section_boundary`
   - Updated anchor detection loop to check aggressive boundaries as fallback
   - Added instrumentation logging

3. **New Files**
   - `backend/core/ownership/reset_strategy.py` - Reset strategy functions
   - `backend/core/instrumentation/transitions.py` - Debug event classes (future use)
   - `scripts/debug_transitions.py` - Debug utility

### Key Design Decisions

1. **Additive not Subtractive**: Aggressive reset strategy doesn't modify strong anchor logic, only adds fallback path.

2. **Prefer Segmentation Over Continuity**: When uncertain, segment (split sections) rather than merge. False splits less damaging than entire-page section collapse.

3. **Heuristic Not ML**: Uses deterministic scoring, not learned models. Maintains interpretability and debugging capability.

4. **Backward Compatible**: All changes are backward compatible. Existing strong anchor logic unchanged.

## Expected Improvements

### Before Changes
- Dense resumes with weak heading styling: Single giant "Unclassified" section
- Multi-section resumes with inconsistent heading emphasis: Sections merge inappropriately
- Resumes with section headings at various positions: Some headings ignored

### After Changes
- Weak heading styling: More sections identified, boundaries more stable
- Inconsistent emphasis: Still merges, but less aggressively
- Variable heading positions: Better positional hinting for section starts

## Validation

### Test Cases

1. **Multi-page section continuity** (existing)
   - Semantic sections still span correct regions
   - Page 2 content not lost
   
2. **Dense resume segmentation** (new)
   - Should detect more section boundaries
   - Should avoid single giant "Unclassified" section

3. **Weak heading detection** (new)
   - Headings with minimal styling still reset ownership
   - Score 0.70-0.85 headings properly handled

4. **False positive prevention** (validation)
   - Generic content (not headings) doesn't trigger resets
   - Only legitimate section starts reset ownership

### Running Tests

```bash
# Run existing tests
uv run pytest backend/tests/test_semantic*.py -v

# Debug on specific resume
SEMFUSION_DEBUG_TRANSITIONS=1 uv run python scripts/debug_transitions.py <pdf_path>

# Check instrumentation output
SEMFUSION_DEBUG_TRANSITIONS=1 uv run python scripts/debug_transitions.py <pdf_path> 2>&1 | grep "ANCHOR\|TRANSITION"
```

## Future Improvements

1. **Spacing-based reset**: Integrate vertical spacing analysis into main pipeline
2. **Page break hinting**: Detect page breaks as section hints
3. **Content flow analysis**: Use reading order to suggest section boundaries
4. **Threshold tuning**: Empirical optimization of aggressive boundary thresholds
5. **Learning from failures**: Log rejected headings and potential false negatives

## Constraints Maintained

✓ No new architecture layers  
✓ No topology systems introduced  
✓ No ML/embeddings added  
✓ No parser rewrite  
✓ No frontend changes  
✓ Multi-page continuation still works  
✓ All changes are additive/localized  
✓ Deterministic, reproducible behavior

## Related Code

- **Heading detection**: `backend/core/headings/pipeline.py`
- **Ownership propagation**: `backend/core/ownership/pipeline.py`
- **Section reconstruction**: `backend/core/sections/pipeline.py`
- **Semantic adapter**: `backend/semantic/adapter.py`
- **Tests**: `backend/tests/test_headings_and_sections.py`, `backend/tests/test_semantic*.py`
