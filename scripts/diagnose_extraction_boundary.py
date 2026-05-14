#!/usr/bin/env python3
"""
CLI tool to run lineage-driven extraction boundary diagnostics.

Traces provenance from PyMuPDF spans through transformations to identify
which stage first violated semantic boundary preservation.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

LOGGER = logging.getLogger(__name__)


def run_diagnostic(pdf_path: Path, output_dir: Path | None = None) -> None:
    """Run lineage forensics on a single PDF."""

    if not pdf_path.exists():
        LOGGER.error(f"PDF not found: {pdf_path}")
        sys.exit(1)

    LOGGER.info(f"Starting lineage forensics for: {pdf_path.name}")

    # Import here to avoid circular dependencies
    from backend.core.extraction.boundary_validator import LineageValidator

    validator = LineageValidator(pdf_path)

    # Determine output path
    if output_dir is None:
        output_dir = Path("artifacts/diagnostics")
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / f"{pdf_path.stem}_lineage_forensics.json"

    # Run diagnostic and save
    validator.save_forensics(output_path)


def run_batch_diagnostic(pdf_dir: Path, output_dir: Path | None = None) -> None:
    """Run diagnostic on all PDFs in a directory."""

    if not pdf_dir.exists():
        LOGGER.error(f"Directory not found: {pdf_dir}")
        sys.exit(1)

    pdfs = list(pdf_dir.glob("*.pdf"))
    if not pdfs:
        LOGGER.warning(f"No PDFs found in {pdf_dir}")
        return

    LOGGER.info(f"Found {len(pdfs)} PDFs to diagnose")

    for pdf_path in pdfs:
        try:
            run_diagnostic(pdf_path, output_dir)
        except Exception as e:
            LOGGER.error(f"Error processing {pdf_path.name}: {e}", exc_info=True)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Perform lineage forensics on resume PDFs to identify extraction boundary violations",
    )
    parser.add_argument(
        "pdf_or_dir",
        type=Path,
        help="Path to PDF file or directory of PDFs",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Output directory for forensic reports (default: artifacts/diagnostics)",
    )

    args = parser.parse_args()

    if args.pdf_or_dir.is_file():
        run_diagnostic(args.pdf_or_dir, args.output_dir)
    elif args.pdf_or_dir.is_dir():
        run_batch_diagnostic(args.pdf_or_dir, args.output_dir)
    else:
        LOGGER.error(f"Not a file or directory: {args.pdf_or_dir}")
        sys.exit(1)


if __name__ == "__main__":
    main()
