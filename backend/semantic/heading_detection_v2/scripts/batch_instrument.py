from __future__ import annotations

import argparse
import csv
from pathlib import Path

from backend.semantic.heading_detection_v2.scripts.export_blocks import instrument_pdf


def combine_csv_files(root_dir: Path, output_csv: Path) -> int:
    feature_files = sorted(root_dir.glob("*/features.csv"))
    fieldnames: list[str] = []
    row_count = 0
    output_csv.parent.mkdir(parents=True, exist_ok=True)

    with output_csv.open("w", newline="", encoding="utf-8") as output:
        writer: csv.DictWriter | None = None
        for features_csv in feature_files:
            with features_csv.open(newline="", encoding="utf-8") as source:
                reader = csv.DictReader(source)
                if reader.fieldnames is None:
                    continue
                if writer is None:
                    fieldnames = reader.fieldnames
                    writer = csv.DictWriter(output, fieldnames=fieldnames)
                    writer.writeheader()
                elif reader.fieldnames != fieldnames:
                    raise ValueError(f"CSV columns do not match: {features_csv}")

                for row in reader:
                    writer.writerow(row)
                    row_count += 1
    return row_count


def instrument_batch(resume_dir: Path, output_base: Path) -> tuple[int, int]:
    resumes = sorted(resume_dir.glob("*.pdf"))
    successful = 0
    for index, resume_path in enumerate(resumes, 1):
        print(f"[{index}/{len(resumes)}] Processing {resume_path.name}")
        try:
            result = instrument_pdf(resume_path, output_base / resume_path.stem)
            print(f"  Exported {result['candidates_exported']} blocks")
            successful += 1
        except Exception as error:
            print(f"  ERROR: {error}")

    combined_count = combine_csv_files(output_base, output_base / "all_features.csv")
    return successful, combined_count


def main() -> None:
    parser = argparse.ArgumentParser(description="Instrument every PDF in a directory.")
    parser.add_argument("resume_dir", type=Path, nargs="?", default=Path("Resumes_PDF"))
    parser.add_argument(
        "output_dir",
        type=Path,
        nargs="?",
        default=Path("debug_v2_instrumentation"),
    )
    args = parser.parse_args()

    if not args.resume_dir.is_dir():
        parser.error(f"Resume directory not found: {args.resume_dir}")

    successful, combined_count = instrument_batch(args.resume_dir, args.output_dir)
    total = len(list(args.resume_dir.glob("*.pdf")))
    print(f"Instrumentation complete: {successful}/{total} PDFs succeeded")
    print(f"Combined {combined_count} rows into {args.output_dir / 'all_features.csv'}")


if __name__ == "__main__":
    main()
