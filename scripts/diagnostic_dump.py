#!/usr/bin/env python3
"""
CLI tool to run entry assembly and role detection diagnostics on real PDFs.

Runs:
1. PdfExtractionPipeline -> raw blocks
2. GeometryNormalizationStage -> normalized blocks
3. assemble_role_candidates() -> detected roles
4. EntryAssemblyEngine().assemble() -> assembled entries

Prints a comprehensive breakdown of blocks, roles, entries, block ownership,
veto signals, and unowned gaps to stdout.
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import sys
from pathlib import Path

# Configure minimal clean logging to avoid cluttering diagnostic output
logging.basicConfig(
    level=logging.WARNING,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

from backend.core.extraction.pipeline import PdfExtractionPipeline
from backend.core.normalization.pipeline import GeometryNormalizationStage
from backend.core.pipeline import PipelineContext
from backend.storage.artifacts import ArtifactStore
from backend.storage.layout import StorageLayout
from backend.core.entries.roles import assemble_role_candidates
from backend.core.entries.assembly import EntryAssemblyEngine, check_veto_rules


def run_diagnostic_dump(pdf_path: Path) -> None:
    """Run extraction + normalization + role detection + entry assembly and print diagnostics."""
    if not pdf_path.exists():
        print(f"❌ PDF not found: {pdf_path}")
        sys.exit(1)

    print("=" * 80)
    print(f"DIAGNOSTIC DUMP FOR: {pdf_path.name}")
    print("=" * 80)

    # 1. Setup temporary storage and context
    workspace_root = Path(__file__).parent.parent
    storage_root = workspace_root / "debug_diagnostic_dump"
    storage_root.mkdir(exist_ok=True)

    layout = StorageLayout(root=storage_root)
    store = ArtifactStore(layout=layout)
    store.ensure()
    context = PipelineContext(
        run_id="diagnostic_dump",
        parser_version="1.0",
        storage_root=storage_root,
    )

    # 2. Run PDF Extraction
    print("\n[1/4] Extracting raw layout blocks...")
    extraction = PdfExtractionPipeline(store=store, render_page_images_enabled=False)
    extraction_result = asyncio.run(extraction.run(pdf_path))
    document = extraction_result.raw_document
    print(f"  ✓ Extracted {len(document.pages)} pages, total {sum(len(p.blocks) for p in document.pages)} blocks.")

    # 3. Normalize Geometry
    print("\n[2/4] Normalizing geometry...")
    normalizer = GeometryNormalizationStage()
    document = asyncio.run(normalizer.run(document, context))

    # Flatten blocks across all pages while preserving original order
    blocks = []
    # Store block index mapping for convenience
    for page in document.pages:
        for block in page.blocks:
            blocks.append(block)

    # Re-index blocks globally to match the single-document traversal model
    for idx, block in enumerate(blocks):
        block.block_index = idx

    print(f"  ✓ Flattened and re-indexed {len(blocks)} blocks globally.")

    # 4. Detect Roles
    print("\n[3/4] Running role candidate detection...")
    roles = assemble_role_candidates(blocks)
    
    # Index roles by block index for block-by-block dump
    roles_by_block = {}
    for role in roles:
        # Resolve block index
        block_idx = getattr(role, "_block_index", None)
        if block_idx is None:
            for i, b in enumerate(blocks):
                if b.block_id == role.block_id:
                    block_idx = i
                    break
        if block_idx is not None:
            roles_by_block[block_idx] = role

    print(f"  ✓ Detected {len(roles)} role candidates across {len(blocks)} blocks.")

    # 5. Assemble Entries
    print("\n[4/4] Assembling entry boundaries...")
    assembly_engine = EntryAssemblyEngine(blocks, roles)
    entries = assembly_engine.assemble()
    print(f"  ✓ Assembled {len(entries)} entry candidates.")

    # -------------------------------------------------------------------------
    # PRINT BLOCK-BY-BLOCK REPORT
    # -------------------------------------------------------------------------
    print("\n" + "=" * 80)
    print("BLOCK-BY-BLOCK DETAIL REPORT")
    print("=" * 80)
    
    for idx, block in enumerate(blocks):
        role = roles_by_block.get(idx)
        role_str = f"[{role.role_type.upper()}] (conf: {role.confidence:.2f})" if role else "[NONE]"
        
        # Check veto rules relative to previous block
        prev_block = blocks[idx - 1] if idx > 0 else None
        veto = check_veto_rules(block, prev_block, blocks, idx)
        veto_str = f" ⚠️ VETO: {veto.rule_name} ({veto.reason})" if veto else ""

        text_snippet = (block.text or "").replace("\n", " ").strip()
        if len(text_snippet) > 60:
            text_snippet = text_snippet[:57] + "..."

        print(f"Block {idx:02d} | BBox: ({block.bbox.x0:6.1f}, {block.bbox.y0:6.1f}) -> ({block.bbox.x1:6.1f}, {block.bbox.y1:6.1f})")
        print(f"         Role: {role_str}{veto_str}")
        print(f"         Text: \"{text_snippet}\"")
        print("-" * 50)

    # -------------------------------------------------------------------------
    # PRINT ASSEMBLED ENTRIES REPORT
    # -------------------------------------------------------------------------
    print("\n" + "=" * 80)
    print("ASSEMBLED ENTRY CANDIDATES REPORT")
    print("=" * 80)

    owned_block_indices = set()

    for e_idx, entry in enumerate(entries):
        # Gather owned block indices from ownership keys
        # The key in block_ownership might be a string ("0", "1"...) or int
        entry_owned_indices = sorted([int(k) for k in entry.block_ownership.keys()])
        owned_block_indices.update(entry_owned_indices)

        print(f"Entry #{e_idx:d} | ID: {entry.entry_id} | Type: {entry.entry_type.value.upper()}")
        print(f"  Boundary: Blocks [{entry.start_block_index:d} -> {entry.end_block_index:d}]")
        print(f"  Confidence: Overall: {entry.overall_confidence:.2f} | Boundary: {entry.boundary_confidence:.2f}")
        
        # Metadata roles detected
        print(f"  Organizations: {[r.text for r in entry.organization_roles]}")
        print(f"  Role Titles  : {[r.text for r in entry.role_title_roles]}")
        print(f"  Date Ranges  : {[r.text for r in entry.date_range_roles]}")
        print(f"  Bullets count: {len(entry.bullet_roles)}")
        
        # Block ownership map detail
        ownership_details = [f"B{k}:{v:.2f}" for k, v in entry.block_ownership.items()]
        print(f"  Block Ownership Map: {', '.join(ownership_details)}")
        
        if entry.ambiguity_markers:
            print(f"  Ambiguity Markers  : {entry.ambiguity_markers}")
            
        # Interior structural details
        if entry.interior:
            interior = entry.interior
            print("  Entry Interior Reconstruction:")
            print(f"    Completeness       : {interior.interior_completeness:.2f} (has_metadata={interior.has_metadata}, has_bullets={interior.has_bullets}, has_paragraphs={interior.has_paragraphs})")
            if interior.metadata_span:
                print(f"    Metadata Span      : Blocks {interior.metadata_span}")
            if interior.bullet_groups:
                print(f"    Bullet Groups ({len(interior.bullet_groups)}):")
                for bg_idx, bg in enumerate(interior.bullet_groups):
                    print(f"      Group {bg_idx} ({bg.bullet_type}): Blocks {bg.block_indices} | indent_level: {bg.indentation_level:.1f} | indent_consistency: {bg.indentation_consistency:.2f} | typo_consistency: {bg.typography_consistency:.2f} | conf: {bg.confidence:.2f}")
            if interior.paragraph_groups:
                print(f"    Paragraph Groups ({len(interior.paragraph_groups)}):")
                for pg_idx, pg in enumerate(interior.paragraph_groups):
                    print(f"      Group {pg_idx} ({pg.position}): Blocks {pg.block_indices} | typo_consistency: {pg.typography_consistency:.2f} | chars: {pg.total_char_count} | conf: {pg.confidence:.2f}")
            if interior.fragment_indices:
                print(f"    Residual Fragments : Blocks {interior.fragment_indices}")
                
        # Coherence scores and signals
        print(f"  Coherence Score    : {entry.coherence_score:.2f}")
        if entry.coherence_signals:
            sig_strs = [f"{k}={v:.2f}" for k, v in entry.coherence_signals.items()]
            print(f"    Signals            : {', '.join(sig_strs)}")
            
        # Print extension trace detail if present
        if entry.extension_trace:
            trace = entry.extension_trace
            print(f"  Continuation Extension Trace:")
            print(f"    Anchor B{trace.anchor_block_index:02d} | \"{trace.anchor_text}\" (anchor conf: {trace.anchor_confidence:.2f})")
            for t in trace.block_traces:
                text_preview = t.block_text_preview.replace("\n", " ").strip()
                if t.attached:
                    print(f"      ↓ B{t.block_index:02d} | \"{text_preview}\"")
                    print(f"        spacing={t.spacing_score:.2f}  indent={t.indentation_score:.2f}  typo={t.typography_score:.2f}  content={t.content_signal_score:.2f}  streak={t.streak_bonus:.2f}")
                    print(f"        score={t.total_block_score:.2f}  momentum={t.running_confidence_before:.2f}→{t.running_confidence_after:.2f}  ✅ ATTACHED")
                else:
                    print(f"      ↓ B{t.block_index:02d} | \"{text_preview}\"")
                    reason_str = t.reject_reason
                    if t.veto_signal:
                        reason_str += f" ({t.veto_signal})"
                    print(f"        score={t.total_block_score:.2f}  momentum={t.running_confidence_before:.2f}→{t.running_confidence_after:.2f}  ⛔ REJECTED: {reason_str}")
            print(f"    Result: Spanned {trace.final_block_count:d} blocks, final momentum: {trace.final_running_confidence:.2f}, termination: {trace.termination_reason}")
            
        print("-" * 60)

    # -------------------------------------------------------------------------
    # PRINT GAPS REPORT
    # -------------------------------------------------------------------------
    print("\n" + "=" * 80)
    print("UNOWNED BLOCKS GAP REPORT")
    print("=" * 80)

    all_indices = set(range(len(blocks)))
    gap_indices = sorted(list(all_indices - owned_block_indices))

    if gap_indices:
        print(f"Found {len(gap_indices)} blocks not owned by any entry:")
        for idx in gap_indices:
            block = blocks[idx]
            role = roles_by_block.get(idx)
            role_type = role.role_type.upper() if role else "NONE"
            text = (block.text or "").replace("\n", " ").strip()
            if len(text) > 70:
                text = text[:67] + "..."
            print(f"  Block {idx:02d} | Role: {role_type} | \"{text}\"")
    else:
        print("🎉 Perfect Coverage! Every block is owned by at least one entry.")
    
    print("=" * 80)
    print("Diagnostic complete.")
    print("=" * 80)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run PDF parser, normalizer, and entry assembly diagnostics.",
    )
    parser.add_argument(
        "pdf_path",
        type=Path,
        help="Path to PDF file to diagnose",
    )
    args = parser.parse_args()
    run_diagnostic_dump(args.pdf_path)


if __name__ == "__main__":
    main()
