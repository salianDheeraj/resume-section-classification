#!/usr/bin/env python3
"""
Heading Detection System - Quick Start Example

This script demonstrates how to use the heading detection system
on resume documents.

Usage:
    uv run backend/semantic/heading_detection/examples.py
"""

from pathlib import Path
from datetime import datetime, timezone

from backend.models import (
    Document, Page, Block, Line, Span, BoundingBox
)
from backend.semantic.heading_detection import (
    HeadingDetectionPipeline,
    FeatureValidationExporter,
)


def create_sample_resume() -> Document:
    """Create a sample resume document for testing."""
    
    doc = Document(
        document_id="sample_resume_001",
        source_path=Path("/tmp/sample_resume.pdf"),
        parser_version="1.0.0",
    )
    
    page = Page(page_index=0, width=612, height=792)
    
    # Sample blocks simulating a real resume
    blocks_data = [
        # Heading 1: EXPERIENCE (should be detected as Level 1 heading)
        {
            "text": "EXPERIENCE",
            "y0": 100, "y1": 120,
            "x0": 50, "x1": 200,
            "font_size": 14.0,
            "is_bold": True,
            "gap_above": 25,
        },
        # Entry: Job title
        {
            "text": "Senior Software Engineer",
            "y0": 140, "y1": 160,
            "x0": 50, "x1": 400,
            "font_size": 11.5,
            "is_bold": False,
            "gap_above": 15,
        },
        # Entry detail: Company and dates
        {
            "text": "TechCorp Inc. | January 2020 - Present",
            "y0": 165, "y1": 180,
            "x0": 50, "x1": 400,
            "font_size": 10.0,
            "is_bold": False,
            "gap_above": 3,
        },
        # Body: Job description
        {
            "text": "Led development of cloud infrastructure serving 10M users",
            "y0": 185, "y1": 200,
            "x0": 50, "x1": 500,
            "font_size": 10.0,
            "is_bold": False,
            "gap_above": 5,
        },
        # Heading 2: EDUCATION (should be detected as Level 1 heading)
        {
            "text": "EDUCATION",
            "y0": 300, "y1": 320,
            "x0": 50, "x1": 180,
            "font_size": 14.0,
            "is_bold": True,
            "gap_above": 80,
        },
        # Entry: Degree
        {
            "text": "Bachelor of Science in Computer Science",
            "y0": 340, "y1": 360,
            "x0": 50, "x1": 400,
            "font_size": 11.0,
            "is_bold": False,
            "gap_above": 15,
        },
        # Entry detail: University and graduation
        {
            "text": "University of California | Graduated May 2019",
            "y0": 365, "y1": 380,
            "x0": 50, "x1": 400,
            "font_size": 10.0,
            "is_bold": False,
            "gap_above": 3,
        },
        # Heading 3: SKILLS (should be detected as Level 1 heading)
        {
            "text": "SKILLS",
            "y0": 450, "y1": 470,
            "x0": 50, "x1": 130,
            "font_size": 14.0,
            "is_bold": True,
            "gap_above": 65,
        },
        # Body: Skill list
        {
            "text": "Python • Java • Go • Kubernetes • AWS • SQL",
            "y0": 490, "y1": 510,
            "x0": 50, "x1": 500,
            "font_size": 10.0,
            "is_bold": False,
            "gap_above": 15,
        },
    ]
    
    # Convert data to Block objects
    for data in blocks_data:
        span = Span(
            text=data["text"],
            bbox=BoundingBox(x0=data["x0"], y0=data["y0"], 
                           x1=data["x1"], y1=data["y1"]),
            font_size=data["font_size"],
            font_name="Arial-Bold" if data["is_bold"] else "Arial",
        )
        line = Line(
            line_index=0,
            text=data["text"],
            bbox=BoundingBox(x0=data["x0"], y0=data["y0"], 
                           x1=data["x1"], y1=data["y1"]),
            spans=[span],
        )
        block = Block(
            block_id=f"block_{len(page.blocks)}",
            block_index=len(page.blocks),
            text=data["text"],
            bbox=BoundingBox(x0=data["x0"], y0=data["y0"], 
                           x1=data["x1"], y1=data["y1"]),
            lines=[line],
        )
        page.blocks.append(block)
    
    doc.pages = [page]
    return doc


def example_1_basic_detection():
    """Example 1: Basic heading detection."""
    
    print("\n" + "="*70)
    print("EXAMPLE 1: Basic Heading Detection")
    print("="*70)
    
    # Create sample document
    document = create_sample_resume()
    print(f"Created sample document with {len(document.pages)} page(s)")
    
    # Create pipeline
    pipeline = HeadingDetectionPipeline()
    
    # Run detection
    print("\nRunning heading detection...")
    result = pipeline.detect(document)
    
    # Display results
    print(f"\n✓ Detection complete!")
    print(f"  Total blocks processed: {result.total_blocks_processed}")
    print(f"  Candidates discovered: {result.candidate_count}")
    print(f"  Heading levels found: {result.cluster_count}")
    
    print(f"\n{'Heading':<30} {'Score':<10} {'Level':<10}")
    print("-" * 50)
    for candidate in result.candidates:
        level = candidate.heading_level or "?"
        print(f"{candidate.text:<30} {candidate.heading_score:<10.3f} {level:<10}")
    
    print(f"\nDiscovered heading levels:")
    for cluster_info in result.heading_level_clusters:
        print(f"  Level {cluster_info['heading_level']}: "
              f"{cluster_info['member_count']} candidates at ~{cluster_info['representative_font_size']:.0f}%")


def example_2_feature_inspection():
    """Example 2: Feature extraction and validation."""
    
    print("\n" + "="*70)
    print("EXAMPLE 2: Feature Extraction and Validation")
    print("="*70)
    
    document = create_sample_resume()
    
    # Export features to CSV for inspection
    exporter = FeatureValidationExporter()
    
    output_dir = Path("debug_heading_features")
    output_dir.mkdir(parents=True, exist_ok=True)
    
    csv_path = output_dir / "sample_resume_features.csv"
    
    print(f"\nExporting features to {csv_path}...")
    count = exporter.export_document_features(document, csv_path)
    
    print(f"✓ Exported {count} blocks to CSV")
    print(f"\nOpen {csv_path} to inspect:")
    print("  - font_size_percentile: Should be high for headings")
    print("  - is_bold: Should be Y for headings")
    print("  - caps_ratio: Should be high for ALL-CAPS headings")
    print("  - gap_above: Should be large for section starts")
    print("  - word_count: Should be low for headings")


def example_3_probability_scores():
    """Example 3: Understanding probability scores."""
    
    print("\n" + "="*70)
    print("EXAMPLE 3: Understanding Probability Scores")
    print("="*70)
    
    document = create_sample_resume()
    pipeline = HeadingDetectionPipeline()
    result = pipeline.detect(document)
    
    print("\nKey principle: Never binary decisions!")
    print("Every block receives probability scores:")
    print("  - heading_probability: P(any kind of heading)")
    print("  - section_probability: P(section header specifically)")
    print("  - entry_probability: P(entry label like 'Job Title')")
    
    print(f"\n{'Text':<30} {'Heading':<12} {'Section':<12} {'Entry':<12}")
    print("-" * 66)
    
    for candidate in result.candidates:
        text = candidate.text[:28]
        print(f"{text:<30} {candidate.heading_score:<12.3f} "
              f"{candidate.section_probability:<12.3f} "
              f"{candidate.entry_probability:<12.3f}")


def example_4_cluster_analysis():
    """Example 4: Analyzing discovered heading clusters."""
    
    print("\n" + "="*70)
    print("EXAMPLE 4: Heading Level Clusters")
    print("="*70)
    
    document = create_sample_resume()
    pipeline = HeadingDetectionPipeline()
    result = pipeline.detect(document)
    
    print("\nDiscovered heading levels (geometrically clustered):")
    print("No semantic understanding - pure typography and spacing\n")
    
    for cluster_info in result.heading_level_clusters:
        level = cluster_info['heading_level']
        members = cluster_info['member_count']
        font = cluster_info['representative_font_size']
        bold = cluster_info['representative_bold']
        caps = cluster_info['representative_caps_ratio']
        gap = cluster_info['representative_gap_above']
        compactness = cluster_info['compactness_score']
        
        print(f"Level {level}:")
        print(f"  Members: {members}")
        print(f"  Font size: {font:.0f}%")
        print(f"  Bold: {bold}")
        print(f"  All-caps ratio: {caps:.2f}")
        print(f"  Gap above: {gap:.0f}px")
        print(f"  Compactness: {compactness:.3f}")
        
        # Show which candidates belong to this level
        candidates_in_level = [
            c for c in result.candidates
            if c.heading_level == level
        ]
        print(f"  Members:")
        for c in candidates_in_level:
            print(f"    - {c.text}")
        print()


def main():
    """Run all examples."""
    
    print("\n╔════════════════════════════════════════════════════════════════════╗")
    print("║     HEADING DETECTION SYSTEM - QUICK START EXAMPLES              ║")
    print("╚════════════════════════════════════════════════════════════════════╝")
    
    # Example 1: Basic detection
    example_1_basic_detection()
    
    # Example 2: Feature inspection
    example_2_feature_inspection()
    
    # Example 3: Probability scores
    example_3_probability_scores()
    
    # Example 4: Cluster analysis
    example_4_cluster_analysis()
    
    print("\n" + "="*70)
    print("SUMMARY")
    print("="*70)
    print("""
The Heading Detection System:

1. EXTRACTS FEATURES from every block (no filtering)
   - Typography, structure, position, text shape, neighbors
   
2. SCORES BLOCKS probabilistically
   - heading_probability, section_probability, entry_probability
   
3. TAGS CANDIDATES from high-scoring blocks
   
4. CLUSTERS CANDIDATES geometrically
   - Discovers heading levels automatically
   
5. FUSES with existing section classifier
   - As supporting evidence, never primary decision

Output: Complete confidence scores for each candidate.
Future systems can reinterpret these scores as needed.
""")
    
    print("For more information, see: HEADING_DETECTION_GUIDE.md")
    print("="*70 + "\n")


if __name__ == "__main__":
    main()
