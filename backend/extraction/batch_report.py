"""
batch_report.py
===============
Batch testing harness for the OCR fallback extraction pipeline.

Runs ExtractionPipeline over a directory of PDF files (or an explicit list),
collects per-document statistics, and exports a CSV summary report.

Collected metrics per document:
    resume_id, pdf_path, extraction_method, page_count, span_count,
    pdf_text_spans, ocr_spans, average_confidence, processing_time_s, error

Usage
-----
    from backend.extraction.batch_report import run_batch

    df = run_batch(
        pdf_dir="/data/resumes",
        output_csv="reports/extraction_report.csv",
        limit=100,
    )
    print(df.groupby("extraction_method").size())
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import List, Optional

from .extraction_pipeline import ExtractionPipeline, ExtractionResult

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def run_batch(
    pdf_dir: Optional[str] = None,
    output_csv: Optional[str] = None,
    pdf_paths: Optional[List[str]] = None,
    limit: int = 100,
    pipeline: Optional[ExtractionPipeline] = None,
) -> "pd.DataFrame":  # type: ignore[name-defined]  # noqa: F821
    """Run the extraction pipeline over a collection of PDFs.

    Parameters
    ----------
    pdf_dir:
        Directory to scan for ``*.pdf`` files.  Mutually exclusive with
        *pdf_paths*.
    output_csv:
        Path to write the CSV summary.  If ``None``, no file is written.
    pdf_paths:
        Explicit list of PDF paths.  Takes precedence over *pdf_dir*.
    limit:
        Maximum number of PDFs to process.
    pipeline:
        Pre-constructed ``ExtractionPipeline``.  Defaults to a new pipeline
        with default settings.  Pass a shared pipeline to reuse the Surya
        inference server across calls.

    Returns
    -------
    pandas.DataFrame
        One row per PDF with the collected statistics.
    """
    try:
        import pandas as pd
    except ImportError as exc:
        raise ImportError(
            "pandas is required for batch_report.  Run: pip install pandas"
        ) from exc

    # Resolve PDF list
    if pdf_paths is not None:
        paths = pdf_paths[:limit]
    elif pdf_dir is not None:
        paths = sorted(Path(pdf_dir).glob("*.pdf"))[:limit]
        paths = [str(p) for p in paths]
    else:
        raise ValueError("Provide either pdf_dir or pdf_paths.")

    if not paths:
        logger.warning("No PDFs found to process.")
        return pd.DataFrame()

    logger.info("Batch extraction: %d PDFs (limit=%d)", len(paths), limit)

    _pipeline = pipeline or ExtractionPipeline()
    results: List[ExtractionResult] = _pipeline.extract_batch(paths)

    rows = [r.stats() for r in results]
    df = pd.DataFrame(rows)

    # Sort by processing time descending so slow documents surface first
    df = df.sort_values("processing_time_s", ascending=False).reset_index(drop=True)

    if output_csv:
        out_path = Path(output_csv)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(out_path, index=False)
        logger.info("Report written: %s (%d rows)", out_path, len(df))

    _log_summary(df)
    return df


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _log_summary(df: "pd.DataFrame") -> None:  # type: ignore[name-defined]  # noqa: F821
    """Log a human-readable summary of batch results."""
    if df.empty:
        return
    total = len(df)
    by_method = df["extraction_method"].value_counts().to_dict()
    avg_time = df["processing_time_s"].mean()
    avg_conf = df["average_confidence"].mean()
    failed = int((df["error"] != "").sum())

    logger.info(
        "Batch summary: %d docs | methods=%s | avg_time=%.2fs | "
        "avg_conf=%.3f | failed=%d",
        total, by_method, avg_time, avg_conf, failed,
    )
