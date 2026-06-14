from __future__ import annotations

import argparse
import csv
import math
from collections import defaultdict
from pathlib import Path

from scipy.stats import chi2_contingency, pointbiserialr


IDENTIFIER_COLUMNS = {
    "document_id",
    "source_path",
    "block_id",
    "page_index",
    "block_index",
    "text",
    "is_heading",
}
TRUE_VALUES = {"1", "true", "t", "yes", "y"}
FALSE_VALUES = {"0", "false", "f", "no", "n"}


def _parse_boolean(value: str) -> int | None:
    normalized = value.strip().lower()
    if normalized in TRUE_VALUES:
        return 1
    if normalized in FALSE_VALUES:
        return 0
    return None


def _parse_number(value: str) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _numeric_result(feature: str, rows: list[dict[str, str]]) -> dict[str, str | float | int] | None:
    pairs = [
        (label, number)
        for row in rows
        if (label := _parse_boolean(row["is_heading"])) is not None
        and (number := _parse_number(row.get(feature, ""))) is not None
    ]
    if len(pairs) < 3 or len({label for label, _ in pairs}) < 2:
        return None
    correlation, p_value = pointbiserialr(
        [label for label, _ in pairs],
        [number for _, number in pairs],
    )
    if not math.isfinite(correlation) or not math.isfinite(p_value):
        return None
    return {
        "feature": feature,
        "type": "numeric",
        "effect": float(correlation),
        "p_value": float(p_value),
        "sample_count": len(pairs),
    }


def _categorical_result(feature: str, rows: list[dict[str, str]]) -> dict[str, str | float | int] | None:
    counts: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for row in rows:
        label = _parse_boolean(row["is_heading"])
        value = row.get(feature, "").strip()
        if label is not None and value:
            counts[value][label] += 1
    if len(counts) < 2:
        return None

    table = list(counts.values())
    if any(sum(column) == 0 for column in zip(*table)):
        return None
    chi_square, p_value, _, _ = chi2_contingency(table)
    sample_count = sum(sum(row) for row in table)
    cramers_v = math.sqrt(chi_square / sample_count) if sample_count else 0.0
    return {
        "feature": feature,
        "type": "categorical",
        "effect": cramers_v,
        "p_value": float(p_value),
        "sample_count": sample_count,
    }


def analyze_features(labeled_csv: Path) -> list[dict[str, str | float | int]]:
    with labeled_csv.open(newline="", encoding="utf-8") as source:
        reader = csv.DictReader(source)
        rows = [row for row in reader if _parse_boolean(row.get("is_heading", "")) is not None]
        fieldnames = reader.fieldnames or []

    if not rows:
        raise ValueError("No labeled rows found. Use true/false, yes/no, or 1/0 in is_heading.")

    results: list[dict[str, str | float | int]] = []
    for feature in fieldnames:
        if feature in IDENTIFIER_COLUMNS:
            continue
        nonempty = [row.get(feature, "") for row in rows if row.get(feature, "").strip()]
        if not nonempty:
            continue
        numeric_count = sum(_parse_number(value) is not None for value in nonempty)
        result = (
            _numeric_result(feature, rows)
            if numeric_count == len(nonempty)
            else _categorical_result(feature, rows)
        )
        if result:
            results.append(result)

    results.sort(key=lambda result: abs(float(result["effect"])), reverse=True)
    output_csv = labeled_csv.parent / "feature_correlations.csv"
    with output_csv.open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(
            output,
            fieldnames=["feature", "type", "effect", "p_value", "sample_count"],
        )
        writer.writeheader()
        writer.writerows(results)
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze manually labeled heading features.")
    parser.add_argument("labeled_csv", type=Path, nargs="?", default=Path("is_heading_labeled.csv"))
    args = parser.parse_args()

    results = analyze_features(args.labeled_csv)
    print(f"Analyzed {len(results)} features. Top discriminators:")
    for index, result in enumerate(results[:15], 1):
        print(
            f"{index:2d}. {result['feature']:<28} "
            f"{result['type']:<11} effect={result['effect']:>7.3f} "
            f"p={result['p_value']:.2e} n={result['sample_count']}"
        )
    print(f"Detailed results: {args.labeled_csv.parent / 'feature_correlations.csv'}")


if __name__ == "__main__":
    main()
