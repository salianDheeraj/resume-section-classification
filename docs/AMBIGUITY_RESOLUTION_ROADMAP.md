# Implementation Roadmap: Ambiguity Resolution & Continuation Stability

**Document Status:** Design Phase (Implementation Priority)  
**Date:** 2026-05-22  
**Audience:** Senior Engineers, Architecture Review  
**Scope:** Fixing localized semantic ambiguity within deterministic structural bounds

---

## Executive Summary

The parser has achieved deterministic PDF extraction and basic structure reconstruction. Current failures are **localized semantic ambiguities** and **continuation instabilities**, not catastrophic parsing failures.

**Key Insight:** The solution lies in bounded local structural reasoning, not ML replacement.

**Three Focus Areas:**
1. **Relative typography normalization** (context-aware heading detection)
2. **Section-constrained semantic interpretation** (school vs company, heading vs title)
3. **Prose continuation refinement** (paragraph fragmentation, momentum stability)

**Architectural Constraint:** All improvements must preserve determinism, traceability, and bounded local reasoning.

---

## Table of Contents

1. [Heading vs Project Title Disambiguation](#1-heading-vs-project-title-disambiguation)
2. [Relative Typography Normalization](#2-relative-typography-normalization)
3. [Whitespace & Isolation Analysis](#3-whitespace--isolation-analysis)
4. [Section-Constrained Semantic Interpretation](#4-section-constrained-semantic-interpretation)
5. [Local Semantic Routing](#5-local-semantic-routing)
6. [Paragraph Continuation Improvements](#6-paragraph-continuation-improvements)
7. [Continuation Momentum Refinement](#7-continuation-momentum-refinement)
8. [Ambiguity Management & Representation](#8-ambiguity-management--representation)
9. [Debugging & Diagnostic Infrastructure](#9-debugging--diagnostic-infrastructure)
10. [Implementation Phases](#10-implementation-phases)
11. [Integration & Rollout Strategy](#11-integration--rollout-strategy)

---

## 1. Heading vs Project Title Disambiguation

### Current Problem

**Symptom:** Project names classified as section headings  
**Root Cause:** Typography heuristics are absolute (e.g., "font-size > 12pt") rather than relative  
**Evidence:** Dense layouts confuse major headings with subsection titles; project titles appear as isolated blocks

### Design Improvement Strategy

#### 1.1 Move from Absolute to Relative Scoring

**Before (Broken):**
```python
is_heading = font_size > 12 and font_weight > 600
```

**After (Context-Aware):**
```python
def heading_score(span, document_profile, local_context):
    """
    Compute heading probability relative to document typography.
    
    Signals:
    - font_size_percentile: how large relative to document median
    - isolation_score: vertical whitespace above/below
    - density_contrast: change in local text density
    - structural_alignment: alignment with previous heading patterns
    """
    
    # 1. Relative font size
    font_size_z_score = (
        (span.font_size - document_profile.median_font_size) / 
        document_profile.font_size_stdev
    )
    font_relative_score = sigmoid(font_size_z_score)
    
    # 2. Isolation (vertical whitespace)
    isolation_score = heading_isolation_scorer(span, local_context)
    
    # 3. Density contrast (sparse headings vs dense body)
    density_score = local_density_contrast(span, local_context)
    
    # 4. Structural alignment (consistency with document heading patterns)
    alignment_score = heading_pattern_consistency(span, document_profile)
    
    # Combine with explicit veto conditions
    final_score = (
        0.35 * font_relative_score +
        0.40 * isolation_score +
        0.15 * density_score +
        0.10 * alignment_score
    )
    
    # Veto: if surrounded by text, likely NOT a heading
    if local_context.neighbors_have_text_continuation:
        final_score *= 0.3  # soft veto
    
    return {
        'confidence': final_score,
        'components': {
            'font_relative': font_relative_score,
            'isolation': isolation_score,
            'density': density_score,
            'alignment': alignment_score
        }
    }
```

#### 1.2 Document Typography Baseline

Establish **DocumentTypographyProfile** early in pipeline:

```python
@dataclass
class DocumentTypographyProfile:
    """
    Aggregate typography statistics from document.
    Built ONCE during extraction, reused throughout pipeline.
    """
    
    # Font size distribution
    font_sizes: list[float]
    median_font_size: float
    font_size_stdev: float
    font_size_quartiles: dict[str, float]  # q25, q50, q75
    
    # Font weight distribution
    font_weights: list[int]
    weight_histogram: dict[int, int]
    dominant_weight: int
    
    # Heading candidates (detected early)
    candidate_heading_sizes: set[float]
    heading_size_ratio: float  # ratio to body text
    
    # Layout density
    average_block_density: float
    dense_region_threshold: float
    sparse_region_threshold: float
    
    # Confidence bounds
    heading_confidence_threshold: float = 0.65
    major_heading_threshold: float = 0.80
    subheading_threshold: float = 0.55
    
    def size_percentile(self, font_size: float) -> float:
        """Return percentile of font_size in document distribution."""
        return percentileofscore(self.font_sizes, font_size)
    
    def is_unusually_large(self, font_size: float) -> bool:
        """True if font_size > 75th percentile."""
        return self.size_percentile(font_size) > 75.0
    
    def is_significantly_large(self, font_size: float) -> bool:
        """True if font_size > 90th percentile (major heading candidate)."""
        return self.size_percentile(font_size) > 90.0
```

#### 1.3 Relative Font Size Normalization

```python
def normalize_font_size_relative(
    span: Span,
    profile: DocumentTypographyProfile
) -> dict[str, float]:
    """
    Convert absolute font size to relative metrics.
    
    Returns:
    - z_score: standard deviations from median
    - percentile: document percentile
    - ratio_to_body: ratio to detected body text size
    - ratio_to_document_median: self-explanatory
    """
    
    body_text_size = profile.median_font_size
    
    return {
        'z_score': (
            (span.font_size - profile.median_font_size) / 
            max(profile.font_size_stdev, 0.5)
        ),
        'percentile': profile.size_percentile(span.font_size),
        'ratio_to_body': span.font_size / body_text_size,
        'ratio_to_median': span.font_size / profile.median_font_size,
        'is_unusually_large': profile.is_unusually_large(span.font_size),
        'is_significantly_large': profile.is_significantly_large(span.font_size),
    }
```

### Key Design Decisions

1. **Build profile once at extraction** → reuse everywhere
2. **Relative metrics only** → avoid hardcoded thresholds
3. **Percentile-based confidence** → robust to template variations
4. **Component scoring** → explainable confidence breakdown
5. **Soft veto conditions** → flexible without total collapse

---

## 2. Relative Typography Normalization

### Design: DocumentTypographyProfile (Deep Dive)

#### 2.1 Initialization Strategy

```python
class DocumentTypographyAnalyzer:
    """
    Analyze document typography patterns.
    Executed once during extraction, before pipeline stages.
    """
    
    @staticmethod
    def analyze_document(spans: list[Span]) -> DocumentTypographyProfile:
        """
        Build aggregate typography profile from all spans.
        """
        
        # 1. Collect all font metrics
        font_sizes = [s.font_size for s in spans if s.font_size]
        font_weights = [s.font_weight for s in spans if s.font_weight]
        
        # 2. Compute statistics
        median_size = statistics.median(font_sizes)
        stdev_size = statistics.stdev(font_sizes) if len(font_sizes) > 2 else 1.0
        
        # 3. Identify natural clusters (potential heading sizes)
        size_clusters = identify_font_size_clusters(font_sizes)
        
        # 4. Estimate body text size (largest cluster)
        body_text_size = size_clusters[0]['mean']  # sorted by frequency
        
        # 5. Compute layout density
        avg_density = compute_average_block_density(spans)
        
        return DocumentTypographyProfile(
            font_sizes=font_sizes,
            median_font_size=median_size,
            font_size_stdev=stdev_size,
            font_size_quartiles={
                'q25': np.percentile(font_sizes, 25),
                'q50': np.percentile(font_sizes, 50),
                'q75': np.percentile(font_sizes, 75),
                'q90': np.percentile(font_sizes, 90),
            },
            font_weights=font_weights,
            weight_histogram=Counter(font_weights),
            dominant_weight=Counter(font_weights).most_common(1)[0][0],
            candidate_heading_sizes=set(s['mean'] for s in size_clusters[1:]),
            heading_size_ratio=size_clusters[1]['mean'] / body_text_size if len(size_clusters) > 1 else 1.2,
            average_block_density=avg_density,
        )
```

#### 2.2 Template Adaptation

Different resume templates have wildly different typography:
- **Sparse templates:** Large fonts, lots of whitespace → low density
- **Dense templates:** Small fonts, tight spacing → high density

```python
def adapt_heading_threshold_to_template(
    profile: DocumentTypographyProfile,
) -> float:
    """
    Adjust heading confidence threshold based on document density.
    
    Sparse documents: headings more obvious → lower threshold (0.55)
    Dense documents: headings harder to distinguish → higher threshold (0.75)
    """
    
    if profile.average_block_density < 0.3:
        # Sparse template → lower threshold
        return 0.55
    elif profile.average_block_density > 0.7:
        # Dense template → higher threshold
        return 0.75
    else:
        # Normal template
        return 0.65
```

#### 2.3 Multi-Tier Heading Classification

```python
class HeadingTierClassification:
    """
    Classify headings into tiers within same document.
    Relative to document's own typography.
    """
    
    MAJOR_HEADING = "major"        # Top-level (EDUCATION, EXPERIENCE)
    SECTION_HEADING = "section"    # Subsection (Company name, School name)
    SUBHEADING = "subheading"      # Sub-subsection (Project title, Skill category)
    NOT_HEADING = "not_heading"
    
    @staticmethod
    def classify_tier(
        heading_score: float,
        profile: DocumentTypographyProfile,
    ) -> str:
        """Classify heading into tier based on confidence and profile."""
        
        major_threshold = adapt_heading_threshold_to_template(profile)
        section_threshold = major_threshold - 0.15
        subheading_threshold = major_threshold - 0.30
        
        if heading_score >= major_threshold:
            return HeadingTierClassification.MAJOR_HEADING
        elif heading_score >= section_threshold:
            return HeadingTierClassification.SECTION_HEADING
        elif heading_score >= subheading_threshold:
            return HeadingTierClassification.SUBHEADING
        else:
            return HeadingTierClassification.NOT_HEADING
```

### Key Design Decisions

1. **Profile built during extraction** → zero cost to pipeline
2. **Cluster-based heading detection** → discovers natural hierarchy
3. **Density-adaptive thresholds** → works across template types
4. **Percentile-based confidence** → robust to outlier fonts
5. **Multi-tier classification** → enables hierarchical reasoning

---

## 3. Whitespace & Isolation Analysis

### Design: HeadingIsolationScorer

**Insight:** Major section headings are spatially isolated. Project titles are often followed by text. This is a strong signal.

#### 3.1 Isolation Scoring Components

```python
@dataclass
class VerticalSpacingContext:
    """Local vertical spacing around a span."""
    
    space_above_mm: float          # millimeters above
    space_below_mm: float          # millimeters below
    preceding_block_density: float  # text density of preceding block
    following_block_density: float  # text density of following block
    line_height_above: float        # distance to previous line
    line_height_below: float        # distance to next line
    is_page_start: bool             # very close to top of page
    is_page_end: bool               # very close to bottom


class HeadingIsolationScorer:
    """
    Measure how isolated a span is from surrounding text.
    High isolation → likely heading.
    Low isolation → likely not a heading.
    """
    
    @staticmethod
    def score_isolation(
        span: Span,
        spacing_context: VerticalSpacingContext,
        profile: DocumentTypographyProfile,
    ) -> float:
        """
        Compute isolation score [0.0, 1.0].
        
        Factors:
        1. Vertical whitespace above
        2. Vertical whitespace below
        3. Asymmetry (more space above or below?)
        4. Density contrast (isolated from dense blocks)
        5. Line height consistency (standard vs compressed)
        """
        
        # 1. Absolute whitespace (normalized to document context)
        line_height_est = profile.median_font_size * 1.2  # typical line height
        
        normalized_space_above = spacing_context.space_above_mm / line_height_est
        normalized_space_below = spacing_context.space_below_mm / line_height_est
        
        # Headings typically have space above AND below
        whitespace_score = min(
            1.0,
            (normalized_space_above + normalized_space_below) / 4.0  # normalize to ~1.0
        )
        
        # 2. Density contrast
        # Headings often surrounded by less dense text
        preceding_contrast = abs(
            spacing_context.preceding_block_density - profile.average_block_density
        )
        following_contrast = abs(
            spacing_context.following_block_density - profile.average_block_density
        )
        
        density_score = (preceding_contrast + following_contrast) / 2.0
        density_score = min(1.0, density_score)
        
        # 3. Asymmetry (more space on one side → likely heading)
        space_ratio = (
            max(normalized_space_above, normalized_space_below) /
            max(min(normalized_space_above, normalized_space_below), 0.1)
        )
        asymmetry_score = min(1.0, space_ratio / 3.0)  # normalize
        
        # 4. Page boundary effects
        boundary_boost = 0.0
        if spacing_context.is_page_start or spacing_context.is_page_end:
            boundary_boost = 0.2  # edges favor headings
        
        # Final isolation score
        final_score = (
            0.40 * whitespace_score +
            0.30 * density_score +
            0.20 * asymmetry_score +
            0.10 * boundary_boost
        )
        
        return final_score
```

#### 3.2 Whitespace vs Density in Different Layouts

```python
class LayoutDensityAnalyzer:
    """
    Understand local layout density patterns.
    Different resume types have different density characteristics.
    """
    
    @staticmethod
    def compute_local_block_density(
        spans_in_region: list[Span],
        region_bbox: BoundingBox,
    ) -> float:
        """
        Estimate text density in a region.
        
        Sparse (< 0.3): lots of whitespace, large gaps
        Normal (0.3-0.7): typical text density
        Dense (> 0.7): tight packing, minimal gaps
        """
        
        if not spans_in_region:
            return 0.0
        
        total_text_height = sum(s.bbox.height for s in spans_in_region)
        region_height = region_bbox.height
        
        density = total_text_height / region_height if region_height > 0 else 0.0
        return min(1.0, density)
    
    @staticmethod
    def analyze_density_pattern(
        spans: list[Span],
        profile: DocumentTypographyProfile,
    ) -> dict[str, float]:
        """
        Analyze how density varies across document.
        Returns density statistics for use in heading detection.
        """
        
        # Divide document into regions
        regions = divide_document_into_regions(spans, num_regions=10)
        
        densities = [
            LayoutDensityAnalyzer.compute_local_block_density(
                region_spans, region.bbox
            )
            for region in regions
        ]
        
        return {
            'average': statistics.mean(densities),
            'median': statistics.median(densities),
            'stdev': statistics.stdev(densities),
            'min': min(densities),
            'max': max(densities),
            'sparse_regions': sum(1 for d in densities if d < 0.3),
            'dense_regions': sum(1 for d in densities if d > 0.7),
        }
```

#### 3.3 Whitespace Interpretation Rules

```python
def interpret_whitespace_signal(
    spacing_context: VerticalSpacingContext,
    profile: DocumentTypographyProfile,
) -> dict[str, str]:
    """
    Interpret what different whitespace patterns mean.
    """
    
    # Rule 1: Large space above AND below → likely major heading
    if (spacing_context.space_above_mm > 6.0 and 
        spacing_context.space_below_mm > 4.0):
        return {'pattern': 'surrounded_isolation', 'confidence': 'high'}
    
    # Rule 2: Space above only → heading at section start
    if spacing_context.space_above_mm > 6.0 and spacing_context.space_below_mm < 2.0:
        return {'pattern': 'top_isolated', 'confidence': 'medium'}
    
    # Rule 3: No significant space → likely body text or subsection
    if spacing_context.space_above_mm < 2.0 and spacing_context.space_below_mm < 2.0:
        return {'pattern': 'inline_text', 'confidence': 'low'}
    
    # Rule 4: Text immediately follows → likely NOT a major heading
    if spacing_context.following_block_density > 0.6:
        return {'pattern': 'dense_following', 'confidence': 'low'}
    
    return {'pattern': 'ambiguous', 'confidence': 'uncertain'}
```

### Key Design Decisions

1. **Whitespace >> absolute font size** → more reliable signal
2. **Normalize to document context** → works across template scales
3. **Density contrast is key** → headings are sparse relative to body
4. **Asymmetry matters** → space distribution is meaningful
5. **Interpret patterns, not rules** → flexible classification

---

## 4. Section-Constrained Semantic Interpretation

### Current Problem

**Symptom:** "Modern School" classified as COMPANY; "Stanford" interpreted as EXPERIENCE  
**Root Cause:** Semantic interpretation ignores section context

### Design: SectionSemanticRouter

#### 4.1 Section-Aware Semantic Interpretation

```python
class SectionSemanticContext:
    """
    Semantic biases based on document section.
    Different sections expect different entity types.
    """
    
    section_type: SectionType
    confidence: float           # how confident we are about section type
    
    # Type-specific priors (not hardcoded rules)
    entity_type_prior: dict[str, float] = None
    
    @staticmethod
    def create_for_education() -> 'SectionSemanticContext':
        """Create semantic context for EDUCATION section."""
        return SectionSemanticContext(
            section_type=SectionType.EDUCATION_QUALIFICATION,
            confidence=0.9,
            entity_type_prior={
                'UNIVERSITY': 0.50,      # highest prior
                'DEGREE': 0.20,
                'INSTITUTION': 0.15,
                'GPA': 0.10,
                'GRADUATION_YEAR': 0.05,
                # Lower priors for experience-like entities
                'COMPANY': 0.02,
                'JOB_TITLE': 0.01,
                'EMPLOYMENT_DATE': 0.01,
            }
        )
    
    @staticmethod
    def create_for_experience() -> 'SectionSemanticContext':
        """Create semantic context for EXPERIENCE section."""
        return SectionSemanticContext(
            section_type=SectionType.EXPERIENCE,
            confidence=0.9,
            entity_type_prior={
                'COMPANY': 0.40,         # highest prior
                'JOB_TITLE': 0.25,
                'EMPLOYMENT_DATES': 0.20,
                'LOCATION': 0.10,
                'ROLE_DESCRIPTION': 0.05,
                # Lower priors for education-like entities
                'UNIVERSITY': 0.01,
                'DEGREE': 0.01,
                'GPA': 0.01,
            }
        )
    
    @staticmethod
    def create_for_projects() -> 'SectionSemanticContext':
        """Create semantic context for PROJECT section."""
        return SectionSemanticContext(
            section_type=SectionType.PROJECT,
            confidence=0.85,
            entity_type_prior={
                'PROJECT_NAME': 0.40,
                'TECHNOLOGY': 0.25,
                'PROJECT_DESCRIPTION': 0.20,
                'REPOSITORY_URL': 0.10,
                'PROJECT_DATE': 0.05,
                # Lower priors for education/experience
                'COMPANY': 0.02,
                'UNIVERSITY': 0.01,
            }
        )
    
    def apply_prior(
        self,
        raw_confidence: float,
        entity_type: str,
    ) -> float:
        """
        Adjust raw classification confidence using section prior.
        
        Formula: adjusted = raw * (1.0 + prior_boost)
        where prior_boost is higher for types aligned with section.
        """
        
        if entity_type not in self.entity_type_prior:
            return raw_confidence * 0.5  # unknown type → penalty
        
        prior = self.entity_type_prior[entity_type]
        
        # Normalize prior to [0.5, 2.0] multiplier range
        normalized_prior = 0.5 + (2.0 * prior)
        
        return raw_confidence * normalized_prior
```

#### 4.2 Semantic Entity Classifier

```python
class SemanticEntityClassifier:
    """
    Classify text spans into semantic entity types.
    Operates in two modes:
    1. Unconstrained: raw semantic classification
    2. Section-constrained: biased by section context
    """
    
    @staticmethod
    def classify_span(
        span: Span,
        section_context: SectionSemanticContext | None = None,
    ) -> dict[str, float]:
        """
        Classify span into entity types with confidence scores.
        
        Returns dictionary mapping entity_type → confidence [0.0, 1.0]
        """
        
        # 1. Generate raw semantic features
        features = extract_semantic_features(span)
        
        # 2. Score each entity type (unconstrained)
        raw_scores = score_entity_types(features)
        
        # 3. Apply section context (if provided)
        if section_context:
            adjusted_scores = {
                entity_type: section_context.apply_prior(confidence, entity_type)
                for entity_type, confidence in raw_scores.items()
            }
        else:
            adjusted_scores = raw_scores
        
        # 4. Normalize to [0.0, 1.0]
        total = sum(adjusted_scores.values())
        if total > 0:
            normalized = {
                entity_type: confidence / total
                for entity_type, confidence in adjusted_scores.items()
            }
        else:
            normalized = adjusted_scores
        
        return normalized


def extract_semantic_features(span: Span) -> dict[str, float]:
    """
    Extract semantic features for entity classification.
    
    Examples:
    - contains_academic_keywords: bool → 0.7 (if True)
    - has_degree_pattern: bool → 0.8 (if True)
    - matches_company_name_list: bool → 0.6 (if True)
    - has_date_pattern: bool → 0.8 (if True)
    - word_length_ratio: float → confidence about entity type
    """
    
    features = {}
    
    # 1. Academic indicators
    if has_academic_keywords(span.text):
        features['academic_indicator'] = 0.8
    
    # 2. Degree patterns (B.S., M.S., Ph.D., etc.)
    if matches_degree_pattern(span.text):
        features['degree_pattern'] = 0.9
    
    # 3. Date patterns (2020-2022, May 2020, etc.)
    if matches_date_pattern(span.text):
        features['date_pattern'] = 0.85
    
    # 4. Company name heuristics (length, capitalization, etc.)
    if looks_like_company_name(span.text):
        features['company_heuristic'] = 0.6
    
    # 5. Location patterns (City, State)
    if matches_location_pattern(span.text):
        features['location_pattern'] = 0.7
    
    return features


def score_entity_types(features: dict[str, float]) -> dict[str, float]:
    """Score each entity type based on features."""
    
    scores = {
        'UNIVERSITY': 0.5,
        'DEGREE': 0.5,
        'COMPANY': 0.5,
        'JOB_TITLE': 0.5,
        'DATE': 0.5,
    }
    
    # Apply feature evidence
    if 'academic_indicator' in features:
        scores['UNIVERSITY'] += features['academic_indicator'] * 0.3
        scores['DEGREE'] += features['academic_indicator'] * 0.2
    
    if 'degree_pattern' in features:
        scores['DEGREE'] += features['degree_pattern'] * 0.4
    
    if 'date_pattern' in features:
        scores['DATE'] += features['date_pattern'] * 0.4
    
    if 'company_heuristic' in features:
        scores['COMPANY'] += features['company_heuristic'] * 0.3
    
    # Clamp to [0.0, 1.0]
    return {k: min(1.0, v) for k, v in scores.items()}
```

#### 4.3 Ambiguity Handling

When ambiguity persists (e.g., "Modern School" could be UNIVERSITY or COMPANY):

```python
@dataclass
class SemanticAmbiguity:
    """Represent persistent semantic ambiguity."""
    
    span: Span
    candidate_types: dict[str, float]  # entity_type → confidence
    reason: str                         # explanation
    section_context: SectionSemanticContext
    
    def primary_type(self) -> str:
        """Return highest confidence type."""
        return max(self.candidate_types, key=self.candidate_types.get)
    
    def has_significant_ambiguity(self) -> bool:
        """True if top 2 types are close in confidence."""
        sorted_types = sorted(
            self.candidate_types.items(),
            key=lambda x: x[1],
            reverse=True
        )
        if len(sorted_types) < 2:
            return False
        
        top1_conf = sorted_types[0][1]
        top2_conf = sorted_types[1][1]
        
        return (top1_conf - top2_conf) < 0.15  # less than 15% margin
    
    def resolve_with_bias(self) -> str:
        """Resolve using section bias, even with ambiguity."""
        
        if not self.has_significant_ambiguity():
            return self.primary_type()
        
        # Ambiguity exists, use section context to break tie
        biased_scores = {
            entity_type: self.section_context.apply_prior(
                confidence, entity_type
            )
            for entity_type, confidence in self.candidate_types.items()
        }
        
        return max(biased_scores, key=biased_scores.get)
```

### Key Design Decisions

1. **Priors, not rules** → flexible interpretation
2. **Section context applies soft bias** → doesn't override evidence
3. **Ambiguity is retained** → not forced to collapse
4. **Confidence scores are multiplicative** → compounding evidence
5. **Explainable confidence** → shows contributing factors

---

## 5. Local Semantic Routing

### Design: SectionSemanticProfile

```python
@dataclass
class SectionSemanticProfile:
    """
    Encapsulates semantic interpretation rules for a resume section.
    NOT hardcoded classification.
    Rather: local semantic constraints and priors.
    """
    
    section_type: SectionType
    
    # Entity type priors (as in section 4)
    entity_type_prior: dict[str, float]
    
    # Semantic constraints (what makes sense in this section)
    allowed_entity_types: set[str]
    forbidden_entity_types: set[str] = None
    
    # Continuity hints
    expects_prose: bool = False      # e.g., PROJECT descriptions are prose-heavy
    expects_bullets: bool = True
    expects_dates: bool = True
    expects_locations: bool = False
    
    # Semantic boundaries (when does an entry end?)
    boundary_signals: list[str] = None
    
    @staticmethod
    def for_education() -> 'SectionSemanticProfile':
        """Semantic profile for EDUCATION section."""
        return SectionSemanticProfile(
            section_type=SectionType.EDUCATION_QUALIFICATION,
            entity_type_prior={
                'UNIVERSITY': 0.50,
                'DEGREE': 0.20,
                'GPA': 0.10,
                'GRADUATION_YEAR': 0.10,
                'MAJOR': 0.10,
            },
            allowed_entity_types={
                'UNIVERSITY', 'DEGREE', 'GPA', 'GRADUATION_YEAR', 'MAJOR'
            },
            forbidden_entity_types={'COMPANY', 'JOB_TITLE', 'MANAGER'},
            expects_prose=False,
            expects_bullets=False,
            expects_dates=True,
            expects_locations=False,
            boundary_signals=['degree_completion', 'graduation_year', 'gpa_reported'],
        )
    
    @staticmethod
    def for_experience() -> 'SectionSemanticProfile':
        """Semantic profile for EXPERIENCE section."""
        return SectionSemanticProfile(
            section_type=SectionType.EXPERIENCE,
            entity_type_prior={
                'COMPANY': 0.35,
                'JOB_TITLE': 0.25,
                'EMPLOYMENT_DATES': 0.20,
                'LOCATION': 0.10,
                'ROLE_DESCRIPTION': 0.10,
            },
            allowed_entity_types={
                'COMPANY', 'JOB_TITLE', 'EMPLOYMENT_DATES', 'LOCATION',
                'ROLE_DESCRIPTION', 'ACHIEVEMENT'
            },
            forbidden_entity_types={'UNIVERSITY', 'DEGREE', 'GPA'},
            expects_prose=True,
            expects_bullets=True,
            expects_dates=True,
            expects_locations=True,
            boundary_signals=['employment_end', 'role_end'],
        )
    
    @staticmethod
    def for_projects() -> 'SectionSemanticProfile':
        """Semantic profile for PROJECT section."""
        return SectionSemanticProfile(
            section_type=SectionType.PROJECT,
            entity_type_prior={
                'PROJECT_NAME': 0.40,
                'TECHNOLOGY': 0.25,
                'PROJECT_DESCRIPTION': 0.20,
                'REPOSITORY_URL': 0.10,
                'PROJECT_DATE': 0.05,
            },
            allowed_entity_types={
                'PROJECT_NAME', 'TECHNOLOGY', 'PROJECT_DESCRIPTION',
                'REPOSITORY_URL', 'PROJECT_DATE', 'ACHIEVEMENT'
            },
            forbidden_entity_types={'COMPANY', 'UNIVERSITY'},
            expects_prose=True,
            expects_bullets=False,
            expects_dates=False,
            expects_locations=False,
            boundary_signals=['project_end'],
        )
    
    def is_semantic_violation(self, entity_type: str) -> bool:
        """Check if entity_type violates section constraints."""
        
        if self.forbidden_entity_types and entity_type in self.forbidden_entity_types:
            return True
        
        if self.allowed_entity_types and entity_type not in self.allowed_entity_types:
            return True
        
        return False
    
    def detect_boundary(self, signals: list[str]) -> bool:
        """Detect entry boundary using semantic signals."""
        
        if not self.boundary_signals:
            return False
        
        return any(signal in self.boundary_signals for signal in signals)


class SectionSemanticRouter:
    """
    Route semantic interpretation based on section context.
    Ensures consistent interpretation within section boundaries.
    """
    
    def __init__(self, section_type: SectionType):
        self.profile = SectionSemanticProfile.for_type(section_type)
    
    def interpret_span(
        self,
        span: Span,
        classifier: SemanticEntityClassifier,
    ) -> dict[str, float]:
        """
        Interpret span using section-constrained semantic routing.
        
        1. Classify span unconstrained
        2. Apply section priors
        3. Check for violations
        4. Return adjusted confidence scores
        """
        
        # 1. Raw classification
        raw_scores = classifier.classify_span(span, section_context=None)
        
        # 2. Apply section priors
        section_context = SectionSemanticContext.create_from_profile(self.profile)
        adjusted_scores = {
            entity_type: section_context.apply_prior(confidence, entity_type)
            for entity_type, confidence in raw_scores.items()
        }
        
        # 3. Penalize violations
        for entity_type in adjusted_scores:
            if self.profile.is_semantic_violation(entity_type):
                adjusted_scores[entity_type] *= 0.1  # strong penalty
        
        # Normalize
        total = sum(adjusted_scores.values())
        if total > 0:
            return {k: v / total for k, v in adjusted_scores.items()}
        
        return adjusted_scores
    
    def detect_section_boundary(self, span: Span, context: list[Span]) -> bool:
        """
        Detect end-of-section using semantic signals.
        """
        
        # Extract boundary signals
        signals = []
        
        # Example: if we see "Skills" or "Projects", EDUCATION section likely ended
        if 'Skills' in span.text or 'Projects' in span.text:
            signals.append('section_transition')
        
        # Check profile boundary signals
        return self.profile.detect_boundary(signals)
```

### Key Design Decisions

1. **Profiles are not hardcoded rules** → they're constraint containers
2. **Soft violations** → not total rejection, just penalty
3. **Section boundary detection** → helps entry assembly
4. **Explicit allowed/forbidden types** → clear semantic constraints
5. **Reusable across documents** → instantiate once per section

---

## 6. Paragraph Continuation Improvements

### Current Problem

**Symptom:** Prose blocks fragment prematurely  
**Root Cause:** Continuation detection over-relies on geometry, underutilizes semantic signals

### Design: ProseContinuationDetector

#### 6.1 Prose Continuation Signals

```python
@dataclass
class ProseContinuationContext:
    """Context for prose continuation detection."""
    
    current_span: Span
    preceding_span: Span | None
    following_span: Span | None
    
    # Structural context
    in_prose_block: bool              # within known prose section
    block_indent_level: float          # indentation of current block
    
    # Geometry context
    line_wrap_detected: bool           # current span wrapped from previous
    alignment_consistent: bool         # x0 aligns with previous line
    vertical_gap_mm: float             # space above current span


class ProseContinuationDetector:
    """
    Detect if a span continues prose from previous line.
    Different rules for prose vs bullets.
    """
    
    @staticmethod
    def is_prose_continuation(
        current: Span,
        preceding: Span | None,
        context: ProseContinuationContext,
    ) -> float:
        """
        Compute continuation probability [0.0, 1.0].
        
        Signals:
        1. Lowercase continuation (line doesn't start with capital)
        2. No punctuation break (line doesn't end sentence)
        3. Geometric alignment (x0 alignment, line wrap)
        4. Semantic continuity (related words, sentence fragments)
        5. Indentation persistence (same indent level)
        """
        
        if not preceding or context.vertical_gap_mm > 4.0:
            return 0.0  # too far apart
        
        scores = {}
        
        # 1. Lowercase continuation
        starts_lowercase = current.text[0].islower()
        scores['lowercase'] = 0.7 if starts_lowercase else 0.2
        
        # 2. Punctuation break detection
        preceding_ends_sentence = preceding.text.rstrip().endswith(('.', '!', '?'))
        scores['no_sentence_end'] = 0.3 if preceding_ends_sentence else 0.9
        
        # 3. Geometric alignment
        x_alignment_match = abs(current.bbox.x0 - preceding.bbox.x0) < 2.0
        scores['x_alignment'] = 0.8 if x_alignment_match else 0.3
        
        # 4. Vertical gap (wrapped lines are close)
        normalized_gap = context.vertical_gap_mm / (current.font_size or 10.0)
        scores['vertical_proximity'] = max(0.0, 1.0 - normalized_gap)
        
        # 5. Indentation consistency
        indent_match = abs(current.bbox.x0 - preceding.bbox.x0) < 5.0
        scores['indent_consistency'] = 0.8 if indent_match else 0.4
        
        # 6. Semantic continuity (if available)
        if has_semantic_features(current):
            scores['semantic'] = compute_semantic_continuity(current, preceding)
        else:
            scores['semantic'] = 0.5  # neutral
        
        # Weighted combination
        final_score = (
            0.25 * scores['lowercase'] +
            0.20 * scores['no_sentence_end'] +
            0.25 * scores['x_alignment'] +
            0.15 * scores['vertical_proximity'] +
            0.10 * scores['indent_consistency'] +
            0.05 * scores['semantic']
        )
        
        return final_score
    
    @staticmethod
    def detect_paragraph_break(
        current: Span,
        preceding: Span,
    ) -> bool:
        """
        Detect hard paragraph break (new paragraph starts).
        """
        
        # Hard breaks:
        # - Large vertical gap (> 6mm)
        # - Significant indent change
        # - Capitalized word after sentence end
        
        if current.bbox.y0 - preceding.bbox.y1 > 6.0:
            return True
        
        if abs(current.bbox.x0 - preceding.bbox.x0) > 10.0:
            return True
        
        if (current.text[0].isupper() and 
            preceding.text.rstrip().endswith(('.', '!', '?'))):
            return True
        
        return False
```

#### 6.2 Wrapped Line Detection

```python
def detect_wrapped_line(
    current: Span,
    preceding: Span,
    document_profile: DocumentTypographyProfile,
) -> bool:
    """
    Detect if current span is a wrapped continuation of preceding line.
    
    Signals:
    - x0 alignment or slight variation
    - vertical gap approximately one line height
    - lowercase start
    """
    
    # Expected gap for wrapped line
    expected_line_height = document_profile.median_font_size * 1.2
    actual_gap = current.bbox.y0 - preceding.bbox.y1
    
    line_height_match = abs(actual_gap - expected_line_height) < 1.0
    
    # X-alignment for wrapped lines (usually same indent)
    x_alignment = abs(current.bbox.x0 - preceding.bbox.x0) < 3.0
    
    # Lowercase start
    lowercase_start = current.text[0].islower() if current.text else False
    
    return line_height_match and x_alignment and lowercase_start
```

#### 6.3 Prose Block Assembly

```python
class ProseBlockAssembler:
    """
    Assemble individual spans into coherent prose blocks.
    Handles wrapped lines, paragraph breaks, and continuation.
    """
    
    def assemble_prose_blocks(
        self,
        spans: list[Span],
        profile: DocumentTypographyProfile,
    ) -> list['ProseBlock']:
        """
        Group spans into prose blocks.
        
        Returns list of ProseBlock objects, each containing:
        - original_spans: constituent spans
        - combined_text: concatenated text
        - confidence: assembly confidence
        """
        
        if not spans:
            return []
        
        blocks = []
        current_block_spans = [spans[0]]
        
        for i in range(1, len(spans)):
            current = spans[i]
            preceding = spans[i - 1]
            
            # Check for paragraph break
            if ProseBlockAssembler.detect_paragraph_break(current, preceding):
                # Finalize current block
                blocks.append(ProseBlock.from_spans(
                    current_block_spans,
                    profile=profile
                ))
                # Start new block
                current_block_spans = [current]
            else:
                # Check for continuation
                continuation_score = ProseContinuationDetector.is_prose_continuation(
                    current, preceding, context=None
                )
                
                if continuation_score > 0.6:
                    # Likely continuation, add to current block
                    current_block_spans.append(current)
                else:
                    # Not a continuation, start new entry
                    blocks.append(ProseBlock.from_spans(
                        current_block_spans,
                        profile=profile
                    ))
                    current_block_spans = [current]
        
        # Finalize last block
        if current_block_spans:
            blocks.append(ProseBlock.from_spans(
                current_block_spans,
                profile=profile
            ))
        
        return blocks


@dataclass
class ProseBlock:
    """Assembled prose block (one or more spans)."""
    
    original_spans: list[Span]
    combined_text: str
    assembly_confidence: float
    
    @staticmethod
    def from_spans(
        spans: list[Span],
        profile: DocumentTypographyProfile,
    ) -> 'ProseBlock':
        """Assemble spans into a prose block."""
        
        combined_text = ' '.join(s.text for s in spans)
        
        # Compute assembly confidence (high if well-aligned)
        confidence = compute_assembly_confidence(spans)
        
        return ProseBlock(
            original_spans=spans,
            combined_text=combined_text,
            assembly_confidence=confidence,
        )
```

### Key Design Decisions

1. **Multiple continuation signals** → not just geometry
2. **Lowercase & punctuation matter** → semantic hints
3. **Wrapped line detection** → specific geometry pattern
4. **Paragraph break detection** → hard boundaries
5. **Confidence scores** → exposes uncertainty

---

## 7. Continuation Momentum Refinement

### Design: ContinuationMomentumTracker

Different content types have different continuation patterns:
- **Bullets:** Hard stops at bullet breaks
- **Prose:** Soft continuation with inertia
- **Dates:** Typically isolated

```python
@dataclass
class ContinuationMomentum:
    """Track continuation state within an entry."""
    
    # Current state
    last_span: Span
    accumulated_confidence: float  # running continuation confidence
    
    # Entry context
    entry_type: str                # "EDUCATION_ENTRY", "EXPERIENCE_ENTRY", "PROJECT"
    content_type: str              # "BULLET", "PROSE", "HEADER", "DATE"
    
    # Momentum tracking
    span_count: int                # spans in current entry
    consecutive_continuations: int # streak of successful continuations
    last_break_reason: str | None  # why did we last stop?


class ContinuationMomentumTracker:
    """
    Track continuation state through entry assembly.
    Different rules for different content types.
    """
    
    @staticmethod
    def should_continue(
        current_span: Span,
        momentum: ContinuationMomentum,
        detector: ProseContinuationDetector,
        profile: DocumentTypographyProfile,
    ) -> tuple[bool, float, str]:
        """
        Decide whether to continue current entry.
        
        Returns:
        - should_continue: bool
        - confidence: [0.0, 1.0]
        - reason: explanation
        """
        
        # Rule set depends on content type
        if momentum.content_type == "BULLET":
            return ContinuationMomentumTracker.should_continue_bullet(
                current_span, momentum
            )
        elif momentum.content_type == "PROSE":
            return ContinuationMomentumTracker.should_continue_prose(
                current_span, momentum, detector, profile
            )
        else:
            return ContinuationMomentumTracker.should_continue_default(
                current_span, momentum
            )
    
    @staticmethod
    def should_continue_bullet(
        current_span: Span,
        momentum: ContinuationMomentum,
    ) -> tuple[bool, float, str]:
        """Bullet continuation rules."""
        
        # Bullets continue until:
        # 1. New bullet character detected
        # 2. Large vertical gap
        # 3. Significant indent change
        
        if current_span.text.lstrip().startswith(('•', '-', '*', '◦')):
            return False, 1.0, "new_bullet_detected"
        
        if current_span.bbox.y0 - momentum.last_span.bbox.y1 > 6.0:
            return False, 0.8, "large_vertical_gap"
        
        # Otherwise, continue
        return True, 0.95, "continuation"
    
    @staticmethod
    def should_continue_prose(
        current_span: Span,
        momentum: ContinuationMomentum,
        detector: ProseContinuationDetector,
        profile: DocumentTypographyProfile,
    ) -> tuple[bool, float, str]:
        """Prose continuation with inertia."""
        
        # Prose has softer boundaries
        # Continuation has momentum
        
        # Check for hard break
        if ProseBlockAssembler.detect_paragraph_break(current_span, momentum.last_span):
            return False, 0.9, "paragraph_break"
        
        # Check for continuation signal
        continuation_score = detector.is_prose_continuation(
            current_span,
            momentum.last_span,
            context=None
        )
        
        # Apply momentum: high confidence accumulation → lower threshold
        momentum_factor = min(
            1.0,
            momentum.accumulated_confidence * 0.2  # up to 20% boost
        )
        
        threshold = 0.4 - momentum_factor  # lower threshold with momentum
        
        should_cont = continuation_score > threshold
        
        reason = (
            "prose_continuation" if should_cont
            else f"low_continuation_score_{continuation_score:.2f}"
        )
        
        return should_cont, continuation_score, reason
    
    @staticmethod
    def should_continue_default(
        current_span: Span,
        momentum: ContinuationMomentum,
    ) -> tuple[bool, float, str]:
        """Default continuation rules."""
        
        vertical_gap = current_span.bbox.y0 - momentum.last_span.bbox.y1
        
        if vertical_gap > 8.0:
            return False, 0.7, "large_gap"
        
        return True, 0.6, "default_continuation"
    
    @staticmethod
    def update_momentum(
        momentum: ContinuationMomentum,
        current_span: Span,
        continuation_confidence: float,
    ) -> ContinuationMomentum:
        """Update momentum state after span."""
        
        new_momentum = ContinuationMomentum(
            last_span=current_span,
            accumulated_confidence=momentum.accumulated_confidence + continuation_confidence,
            entry_type=momentum.entry_type,
            content_type=momentum.content_type,
            span_count=momentum.span_count + 1,
            consecutive_continuations=(
                momentum.consecutive_continuations + 1
                if continuation_confidence > 0.5
                else 0
            ),
            last_break_reason=momentum.last_break_reason,
        )
        
        return new_momentum
```

### Key Design Decisions

1. **Different rules per content type** → bullets vs prose
2. **Momentum is explicit** → accumulated confidence
3. **Soft thresholds for prose** → lower with momentum
4. **Hard stops for bullets** → structural clarity
5. **Reason tracking** → debugging aid

---

## 8. Ambiguity Management & Representation

### Design: Bounded Ambiguity Retention

Instead of forcing semantic collapse, retain ambiguity until resolved:

```python
@dataclass
class AmbiguityRecord:
    """Represent semantic ambiguity in trace."""
    
    # Location
    span_id: str
    stage: str              # which pipeline stage detected ambiguity
    
    # Candidates
    primary_candidate: str
    primary_confidence: float
    alternative_candidates: dict[str, float]  # entity_type → confidence
    
    # Context
    section_context: SectionType
    contributing_signals: list[str]
    
    # Resolution
    resolved: bool = False
    resolution_stage: str | None = None
    resolution_reason: str | None = None
    
    def has_significant_ambiguity(self) -> bool:
        """True if alternatives are close to primary."""
        
        if not self.alternative_candidates:
            return False
        
        max_alt = max(self.alternative_candidates.values())
        
        return (self.primary_confidence - max_alt) < 0.15


class AmbiguityTracker:
    """
    Track and manage semantic ambiguities throughout pipeline.
    """
    
    def __init__(self):
        self.ambiguities: list[AmbiguityRecord] = []
    
    def record_ambiguity(
        self,
        span_id: str,
        stage: str,
        primary: str,
        primary_conf: float,
        alternatives: dict[str, float],
        section: SectionType,
        signals: list[str],
    ) -> None:
        """Record a detected ambiguity."""
        
        record = AmbiguityRecord(
            span_id=span_id,
            stage=stage,
            primary_candidate=primary,
            primary_confidence=primary_conf,
            alternative_candidates=alternatives,
            section_context=section,
            contributing_signals=signals,
        )
        
        self.ambiguities.append(record)
    
    def resolve_ambiguities(
        self,
        resolution_stage: str,
        resolver_fn: Callable[[AmbiguityRecord], tuple[str, str]],
    ) -> None:
        """
        Resolve ambiguities using provided resolver function.
        
        Args:
            resolution_stage: name of stage doing resolution
            resolver_fn: function that returns (resolved_type, reason)
        """
        
        for ambiguity in self.ambiguities:
            if not ambiguity.has_significant_ambiguity():
                continue
            
            resolved_type, reason = resolver_fn(ambiguity)
            
            ambiguity.resolved = True
            ambiguity.resolution_stage = resolution_stage
            ambiguity.resolution_reason = reason
    
    def to_trace_records(self) -> list[dict]:
        """Convert ambiguities to trace records for logging."""
        
        records = []
        
        for ambiguity in self.ambiguities:
            record = {
                'type': 'AMBIGUITY',
                'span_id': ambiguity.span_id,
                'detected_stage': ambiguity.stage,
                'primary': {
                    'type': ambiguity.primary_candidate,
                    'confidence': ambiguity.primary_confidence,
                },
                'alternatives': ambiguity.alternative_candidates,
                'section': ambiguity.section_context.value,
                'signals': ambiguity.contributing_signals,
                'resolved': ambiguity.resolved,
                'resolution': {
                    'stage': ambiguity.resolution_stage,
                    'reason': ambiguity.resolution_reason,
                } if ambiguity.resolved else None,
            }
            
            records.append(record)
        
        return records
```

### Key Design Decisions

1. **Ambiguity is first-class** → not hidden
2. **Retained through pipeline** → can resolve later
3. **Explicit resolution** → shows when/why ambiguity resolves
4. **Trace integration** → visible in diagnostics
5. **Non-destructive** → original candidates preserved

---

## 9. Debugging & Diagnostic Infrastructure

### Expanded Trace Infrastructure

Every decision gets full diagnostic recording:

```python
@dataclass
class HeadingDetectionTrace:
    """Detailed trace for heading detection."""
    
    span_id: str
    text: str
    
    # Score components
    typography_score: float
    isolation_score: float
    density_score: float
    alignment_score: float
    
    # Component details
    font_size_percentile: float
    z_score: float
    space_above_mm: float
    space_below_mm: float
    local_density: float
    document_density: float
    
    # Final decision
    final_score: float
    is_heading: bool
    heading_tier: str  # MAJOR, SECTION, SUBHEADING, NOT
    
    # Veto signals (if applied)
    vetoes: list[str] = None
    
    def to_dict(self) -> dict:
        """Convert to JSON-serializable dict."""
        return {
            'span_id': self.span_id,
            'text': self.text,
            'scores': {
                'typography': self.typography_score,
                'isolation': self.isolation_score,
                'density': self.density_score,
                'alignment': self.alignment_score,
                'final': self.final_score,
            },
            'decision': {
                'is_heading': self.is_heading,
                'tier': self.heading_tier,
            },
            'analysis': {
                'font_size_percentile': self.font_size_percentile,
                'z_score': self.z_score,
                'vertical_spacing_mm': {
                    'above': self.space_above_mm,
                    'below': self.space_below_mm,
                },
                'density': {
                    'local': self.local_density,
                    'document_avg': self.document_density,
                },
            },
            'vetoes': self.vetoes or [],
        }


@dataclass
class SemanticRoutingTrace:
    """Detailed trace for semantic routing decisions."""
    
    span_id: str
    section_type: SectionType
    
    # Raw classification
    raw_scores: dict[str, float]
    
    # Section bias applied
    biased_scores: dict[str, float]
    
    # Final decision
    chosen_type: str
    final_confidence: float
    
    # Violations detected
    violations: list[str] = None
    
    def to_dict(self) -> dict:
        return {
            'span_id': self.span_id,
            'section': self.section_type.value,
            'classification': {
                'raw': self.raw_scores,
                'biased': self.biased_scores,
                'chosen': self.chosen_type,
                'confidence': self.final_confidence,
            },
            'violations': self.violations or [],
        }


@dataclass
class ContinuationTrace:
    """Detailed trace for continuation decisions."""
    
    span_id: str
    preceding_span_id: str
    
    # Score components
    lowercase_score: float
    punctuation_score: float
    alignment_score: float
    vertical_proximity_score: float
    
    # Final decision
    final_score: float
    should_continue: bool
    reason: str
    
    # Momentum state
    accumulated_momentum: float
    consecutive_continuations: int


class TraceRecorder:
    """
    Central trace recording system.
    Captures all scoring decisions.
    """
    
    def __init__(self):
        self.heading_traces: list[HeadingDetectionTrace] = []
        self.semantic_traces: list[SemanticRoutingTrace] = []
        self.continuation_traces: list[ContinuationTrace] = []
        self.ambiguity_records: list[AmbiguityRecord] = []
    
    def record_heading_analysis(self, trace: HeadingDetectionTrace) -> None:
        """Record heading detection decision."""
        self.heading_traces.append(trace)
    
    def record_semantic_routing(self, trace: SemanticRoutingTrace) -> None:
        """Record semantic routing decision."""
        self.semantic_traces.append(trace)
    
    def record_continuation(self, trace: ContinuationTrace) -> None:
        """Record continuation decision."""
        self.continuation_traces.append(trace)
    
    def export_diagnostics(self) -> dict:
        """Export all traces for analysis."""
        
        return {
            'heading_analysis': [t.to_dict() for t in self.heading_traces],
            'semantic_routing': [t.to_dict() for t in self.semantic_traces],
            'continuation': [t.to_dict() for t in self.continuation_traces],
            'ambiguities': [a.to_dict() for a in self.ambiguity_records],
            'summary': {
                'total_headings_detected': sum(
                    1 for t in self.heading_traces if t.is_heading
                ),
                'ambiguities': len(self.ambiguity_records),
                'unresolved_ambiguities': sum(
                    1 for a in self.ambiguity_records if not a.resolved
                ),
            }
        }
```

### Key Design Decisions

1. **Every scoring decision is traced** → no black boxes
2. **Score components are individual** → understand contribution
3. **Veto signals are explicit** → why did something fail?
4. **Ambiguity tracking** → resolution visibility
5. **Exportable diagnostics** → UI and analysis tools

---

## 10. Implementation Phases

### Phase 1: Foundation (Weeks 1-3)
**Priority: Critical path for ambiguity resolution**

#### P1.1 DocumentTypographyProfile

**Deliverables:**
- `DocumentTypographyAnalyzer` class (extraction stage integration)
- Clustering algorithm for font size discovery
- Profile initialization and caching

**Metrics:**
- Correctly identifies dominant body font size (95%+ accuracy)
- Generates consistent profiles across templates

**Testing:**
- Unit tests: font size clustering
- Integration tests: profile creation during extraction

#### P1.2 Relative Typography Scoring

**Deliverables:**
- `heading_score()` function with relative metrics
- Z-score, percentile, ratio computations
- Component weighting (font, isolation, density, alignment)

**Metrics:**
- Heading detection F1 score improves from 0.72 → 0.82

**Testing:**
- Regression tests on current failure cases
- Cross-template validation

#### P1.3 HeadingIsolationScorer

**Deliverables:**
- Vertical spacing context extraction
- Isolation scoring algorithm
- Whitespace pattern interpretation

**Metrics:**
- Isolation scores differentiate major headings from subsections
- Dense layout handling (no false positives in tight layouts)

**Testing:**
- Unit tests: spacing calculations
- Integration: combine with typography scoring

### Phase 2: Section Routing (Weeks 4-6)
**Priority: Fix school vs company confusion**

#### P2.1 SectionSemanticProfile & Router

**Deliverables:**
- Profile definitions for EDUCATION, EXPERIENCE, PROJECTS
- `SectionSemanticRouter` class
- Entity type prior application

**Metrics:**
- Reduce SCHOOL ↔ COMPANY confusion by 60%
- Maintain <5% false positive rate for forbidden entities

**Testing:**
- Unit tests: prior application
- Integration: section-constrained classification

#### P2.2 SemanticAmbiguity Management

**Deliverables:**
- `AmbiguityRecord` data structure
- `AmbiguityTracker` class
- Trace integration

**Metrics:**
- Ambiguous entities are retained (not forced to collapse)
- Resolution traces show confidence evolution

**Testing:**
- Unit tests: ambiguity detection
- Trace validation

### Phase 3: Prose Handling (Weeks 7-9)
**Priority: Fix paragraph fragmentation & continuation**

#### P3.1 ProseContinuationDetector

**Deliverables:**
- Continuation signal extraction (lowercase, punctuation, geometry)
- Wrapped line detection
- Paragraph break detection

**Metrics:**
- Prose continuation F1: 0.75+
- Paragraph boundaries correctly identified (90%+)

**Testing:**
- Unit tests: signal extraction
- Regression tests: prose layouts

#### P3.2 ProseBlockAssembler

**Deliverables:**
- Block assembly from spans
- Wrapped line handling
- Confidence scoring

**Metrics:**
- Prose blocks assemble without fragmentation
- Assembly confidence scores calibrated

**Testing:**
- Integration tests: end-to-end assembly
- Cross-layout validation

#### P3.3 ContinuationMomentumTracker

**Deliverables:**
- Momentum state tracking
- Per-content-type rules (bullets vs prose)
- Momentum-based threshold adaptation

**Metrics:**
- Prose entries don't terminate early
- Bullet boundaries correctly identified

**Testing:**
- Unit tests: momentum updates
- Integration: entry assembly with momentum

### Phase 4: Diagnostics & Refinement (Weeks 10-12)
**Priority: Explainability and tuning**

#### P4.1 Expanded Trace Infrastructure

**Deliverables:**
- `HeadingDetectionTrace`, `SemanticRoutingTrace`, `ContinuationTrace`
- `TraceRecorder` class
- Diagnostic export formats

**Metrics:**
- All scoring decisions captured in traces
- Trace size < 5% document size

**Testing:**
- Unit tests: trace serialization
- Integration: trace completeness

#### P4.2 Parameter Tuning

**Deliverables:**
- Scoring weight optimization
- Confidence threshold calibration
- Cross-template validation

**Metrics:**
- F1 scores stabilize across 10+ templates
- Ambiguity rates < 15% (previously high)

**Testing:**
- Ablation studies: component importance
- Cross-validation: generalization

---

## 11. Integration & Rollout Strategy

### Integration Points

#### 11.1 Pipeline Integration

```python
# backend/core/pipeline.py modifications

class DocumentTypographyAnalysis(PipelineStage):
    """Early stage: build typography profile."""
    
    async def run(self, document: RawDocument, context: PipelineContext) -> RawDocument:
        analyzer = DocumentTypographyAnalyzer()
        profile = analyzer.analyze_document(document.spans)
        context.metadata['typography_profile'] = profile
        return document


class RelativeHeadingDetection(PipelineStage):
    """Heading detection using relative typography."""
    
    async def run(self, document: Document, context: PipelineContext) -> Document:
        profile = context.metadata['typography_profile']
        trace_recorder = context.metadata.get('trace_recorder', TraceRecorder())
        
        for span in document.spans:
            score = heading_score(span, profile, local_context)
            
            heading_trace = HeadingDetectionTrace(...)
            trace_recorder.record_heading_analysis(heading_trace)
            
            if score['confidence'] > profile.heading_confidence_threshold:
                span.is_heading = True
                span.heading_tier = score['tier']
        
        return document


class SectionSemanticConstraint(PipelineStage):
    """Apply section-constrained semantic interpretation."""
    
    async def run(self, document: Document, context: PipelineContext) -> Document:
        trace_recorder = context.metadata.get('trace_recorder', TraceRecorder())
        
        for section in document.sections:
            router = SectionSemanticRouter(section.section_type)
            
            for span in section.spans:
                scores = router.interpret_span(span, classifier)
                semantic_trace = SemanticRoutingTrace(...)
                trace_recorder.record_semantic_routing(semantic_trace)
        
        return document


class ProseContinuationAnalysis(PipelineStage):
    """Detect prose blocks and continuation."""
    
    async def run(self, document: Document, context: PipelineContext) -> Document:
        profile = context.metadata['typography_profile']
        trace_recorder = context.metadata.get('trace_recorder', TraceRecorder())
        
        prose_blocks = ProseBlockAssembler().assemble_prose_blocks(
            document.spans, profile
        )
        
        # ... attach prose blocks to document
        
        return document
```

#### 11.2 Configuration Management

```python
# backend/core/config.py additions

class HeadingDetectionConfig(BaseSettings):
    """Heading detection parameters."""
    
    # Thresholds
    heading_confidence_threshold: float = 0.65
    major_heading_threshold: float = 0.80
    
    # Scoring weights
    font_relative_weight: float = 0.35
    isolation_weight: float = 0.40
    density_weight: float = 0.15
    alignment_weight: float = 0.10
    
    # Isolation parameters
    min_space_above_mm: float = 2.0
    min_space_below_mm: float = 2.0
    
    # Enable/disable
    enable_relative_typography: bool = True
    enable_ambiguity_tracking: bool = True


class SemanticRoutingConfig(BaseSettings):
    """Semantic routing parameters."""
    
    enable_section_constraints: bool = True
    enable_ambiguity_retention: bool = True
    
    # Prior scaling
    prior_boost_scale: float = 2.0
    violation_penalty: float = 0.1


class ProseConfig(BaseSettings):
    """Prose continuation parameters."""
    
    enable_prose_detection: bool = True
    continuation_threshold_default: float = 0.6
    momentum_boost_factor: float = 0.2
    
    max_gap_for_continuation_mm: float = 4.0
    large_gap_threshold_mm: float = 6.0
```

### Deployment Strategy

#### Phase 1: Internal Validation
- Run on 50 diverse resume templates
- Compare outputs with previous parser (regressions?)
- Validate trace quality

#### Phase 2: Canary Rollout
- Enable for 10% of production traffic
- Monitor for failures, ambiguity rates
- Collect performance metrics

#### Phase 3: Staged Expansion
- 25% → 50% → 100% over 2 weeks
- Real-time monitoring of key metrics
- Rollback plan if needed

#### Phase 4: Optimization
- Tune thresholds based on production data
- Optimize trace size/performance
- Document lessons learned

### Key Metrics to Monitor

| Metric | Target | Current |
|--------|--------|---------|
| Heading F1 Score | 0.85+ | 0.72 |
| School ↔ Company Confusion | < 5% | ~25% |
| Prose Fragmentation | < 10% | ~40% |
| Unresolved Ambiguities | < 15% | High |
| Trace Overhead | < 5% | TBD |
| Processing Time | < 2% slowdown | TBD |

---

## Summary: Design Principles

1. **Relative > Absolute**
   - Relative typography metrics work across templates
   - Absolute thresholds brittle and template-specific

2. **Signals > Rules**
   - Multiple signals with weights
   - Soft veto conditions instead of hard rules

3. **Bounded Reasoning**
   - Local structural analysis, not global optimization
   - Explicit uncertainty representation

4. **Explainability First**
   - Every decision has trace record
   - Components visible and debuggable

5. **Ambiguity is Data**
   - Retain ambiguous candidates
   - Resolve with context, not collapse

6. **Determinism Preserved**
   - All improvements preserve reproducibility
   - No ML models, no stochasticity

---

## Next Steps

1. **Week 1:** Implement `DocumentTypographyProfile` + integration tests
2. **Week 2:** Implement `relative heading_score()` + validate on templates
3. **Week 3:** Implement `HeadingIsolationScorer` + whitespace analysis
4. **Week 4:** Implement `SectionSemanticRouter` + ambiguity tracking
5. **Week 5-6:** Implement prose continuation + momentum tracking
6. **Week 7+:** Diagnostics, tuning, rollout

---

**Document Status:** Ready for architecture review and detailed implementation planning

