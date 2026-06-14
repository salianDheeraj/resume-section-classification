from __future__ import annotations

import argparse
from pathlib import Path

from backend.core.extraction.pipeline import PdfExtractionPipeline
from backend.semantic.heading_detection_v2 import instrument_document


def instrument_pdf(pdf_path: Path, output_dir: Path) -> dict:
    extraction = PdfExtractionPipeline().extract(pdf_path)
    return instrument_document(extraction.raw_document, output_dir)


def main() -> None:
    parser = argparse.ArgumentParser(description="Export raw blocks and heading-analysis features from one PDF.")
    parser.add_argument("pdf_path", type=Path)
    parser.add_argument("output_dir", type=Path, nargs="?")
    args = parser.parse_args()

    if not args.pdf_path.is_file():
        parser.error(f"PDF not found: {args.pdf_path}")

    output_dir = args.output_dir or Path("debug_v2_instrumentation") / args.pdf_path.stem
    result = instrument_pdf(args.pdf_path, output_dir)
    print(f"Exported {result['blocks_exported']} blocks to {result['output_dir']}")


if __name__ == "__main__":
    main()
