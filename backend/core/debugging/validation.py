"""Deterministic output validation for resume parsing pipeline."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from backend.core.config import get_settings
from backend.core.extraction.pdf import extract_pdf_document
from backend.core.versioning import parser_fingerprint
from backend.models import Document


@dataclass(slots=True)
class ValidationResult:
    """Result of a determinism validation test."""

    test_name: str
    passed: bool
    message: str
    details: dict[str, Any] = field(default_factory=dict)
    """Additional diagnostic information."""


class DeterministicValidator:
    """Validate that pipeline outputs are deterministic."""

    @staticmethod
    async def assert_deterministic_extraction(
        pdf_path: Path,
        runs: int = 3,
    ) -> ValidationResult:
        """Verify that PDF extraction produces identical output across runs.

        Runs extraction N times and validates:
        - All extracted documents have identical block structure
        - All texts are identical
        - All bounding boxes are identical
        - Parser fingerprint is consistent

        Args:
            pdf_path: Path to PDF file to extract.
            runs: Number of extraction runs.

        Returns:
            ValidationResult with pass/fail status.
        """
        if not pdf_path.exists():
            return ValidationResult(
                test_name="deterministic_extraction",
                passed=False,
                message=f"PDF file not found: {pdf_path}",
                details={"path": str(pdf_path)},
            )

        extracted_docs = []
        hashes = []

        for i in range(runs):
            try:
                doc = await extract_pdf_document(pdf_path)
                extracted_docs.append(doc)

                # Hash document content
                serialized = _serialize_document(doc)
                doc_hash = hashlib.sha256(serialized.encode()).hexdigest()
                hashes.append(doc_hash)
            except Exception as e:
                return ValidationResult(
                    test_name="deterministic_extraction",
                    passed=False,
                    message=f"Extraction failed on run {i + 1}: {str(e)}",
                    details={"error": str(e), "run": i + 1},
                )

        unique_hashes = set(hashes)

        if len(unique_hashes) == 1:
            return ValidationResult(
                test_name="deterministic_extraction",
                passed=True,
                message=f"Extraction is deterministic across {runs} runs",
                details={"hash": hashes[0]},
            )
        else:
            return ValidationResult(
                test_name="deterministic_extraction",
                passed=False,
                message=f"Extraction produced {len(unique_hashes)} different outputs across {runs} runs",
                details={"hashes": hashes},
            )

    @staticmethod
    async def assert_deterministic_ordering(
        document: Document,
        runs: int = 3,
    ) -> ValidationResult:
        """Verify that reading-order reconstruction is deterministic.

        Re-runs ordering N times and verifies order_index sequences are identical.

        Args:
            document: Normalized document to order.
            runs: Number of ordering runs.

        Returns:
            ValidationResult with pass/fail status.
        """
        from backend.core.pipeline import PipelineContext
        from backend.core.reading_graph.pipeline import ReadingGraphBuilder
        from uuid import uuid4

        ordered_docs = []
        order_sequences = []

        for i in range(runs):
            try:
                context = PipelineContext(
                    run_id=str(uuid4()),
                    parser_version=document.parser_version,
                    storage_root=get_settings().storage_root,
                )

                stage = ReadingGraphBuilder()
                result = await stage.run(document, context)
                ordered_docs.append(result)

                # Extract order_index sequence for comparison
                sequence = [
                    node.order_index for node in sorted(
                        result.reading_order_nodes,
                        key=lambda n: (n.page_index, n.order_index),
                    )
                ]
                order_sequences.append(sequence)
            except Exception as e:
                return ValidationResult(
                    test_name="deterministic_ordering",
                    passed=False,
                    message=f"Ordering failed on run {i + 1}: {str(e)}",
                    details={"error": str(e), "run": i + 1},
                )

        # Verify all sequences are identical
        first_sequence = order_sequences[0]
        all_identical = all(seq == first_sequence for seq in order_sequences)

        if all_identical:
            return ValidationResult(
                test_name="deterministic_ordering",
                passed=True,
                message=f"Reading order is deterministic across {runs} runs",
                details={"sequence_length": len(first_sequence)},
            )
        else:
            return ValidationResult(
                test_name="deterministic_ordering",
                passed=False,
                message=f"Reading order varied across {runs} runs",
                details={
                    "sequences": order_sequences,
                    "unique_count": len(set(tuple(s) for s in order_sequences)),
                },
            )

    @staticmethod
    async def assert_parser_version_stable(
        document: Document,
    ) -> ValidationResult:
        """Verify that parser version and fingerprint are consistent.

        Args:
            document: Document to validate.

        Returns:
            ValidationResult with pass/fail status.
        """
        current_fingerprint = parser_fingerprint()

        if document.fingerprint is None:
            return ValidationResult(
                test_name="parser_version_stable",
                passed=False,
                message="Document fingerprint is None",
                details={"expected": current_fingerprint},
            )

        if document.fingerprint == current_fingerprint:
            return ValidationResult(
                test_name="parser_version_stable",
                passed=True,
                message=f"Parser version is stable: {document.parser_version}",
                details={
                    "fingerprint": document.fingerprint,
                    "parser_version": document.parser_version,
                },
            )
        else:
            return ValidationResult(
                test_name="parser_version_stable",
                passed=False,
                message="Parser fingerprint mismatch",
                details={
                    "document_fingerprint": document.fingerprint,
                    "current_fingerprint": current_fingerprint,
                },
            )

    @staticmethod
    async def run_validation_suite(
        pdf_path: Path,
    ) -> list[ValidationResult]:
        """Run complete determinism validation suite.

        Tests:
        - Deterministic extraction (3 runs)
        - Deterministic ordering (3 runs)
        - Parser version stability

        Args:
            pdf_path: Path to PDF to validate.

        Returns:
            List of ValidationResult objects.
        """
        results = []

        # Test 1: Extraction determinism
        result = await DeterministicValidator.assert_deterministic_extraction(
            pdf_path,
            runs=3,
        )
        results.append(result)

        if result.passed:
            # Extract once for ordering test
            doc = await extract_pdf_document(pdf_path)

            # Test 2: Ordering determinism
            result = await DeterministicValidator.assert_deterministic_ordering(
                doc,
                runs=3,
            )
            results.append(result)

            # Test 3: Version stability
            result = await DeterministicValidator.assert_parser_version_stable(doc)
            results.append(result)

        return results


def _serialize_document(doc: Document) -> str:
    """Serialize document in canonical form for hashing.

    Args:
        doc: Document to serialize.

    Returns:
        JSON string in deterministic order.
    """
    from backend.utils.json import dumps

    return dumps(doc.model_dump(mode="json"))
