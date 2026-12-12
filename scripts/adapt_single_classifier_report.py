"""Convert a single-classifier threshold report to the ensemble report format."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--threshold-report", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    source_path = args.threshold_report.resolve()
    source = json.loads(source_path.read_text(encoding="utf-8"))
    if source.get("test_set_used") is not False:
        raise ValueError("Source threshold report must be validation-only")
    checkpoint = Path(source["checkpoint"]).resolve()
    if not checkpoint.is_file():
        raise FileNotFoundError(f"Classifier checkpoint does not exist: {checkpoint}")
    selected_metrics = source.get(
        "selected_validation_metrics",
        source["best_macro_f1_threshold"],
    )
    report = {
        "ensemble": "single checkpoint adapter",
        "checkpoints": [str(checkpoint)],
        "weights": [1.0],
        "validation_csv": source["validation_csv"],
        "validation_samples": source["validation_samples"],
        "selected_validation_metrics": selected_metrics,
        "selected_threshold": source["selected_threshold"],
        "selection_rule": source["selection_rule"],
        "test_set_used": False,
        "source_threshold_report": str(source_path),
    }
    output_path = args.output or source_path.parent / "ensemble_compatible_report.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    print(f"Compatible classifier report: {output_path}")


if __name__ == "__main__":
    main()
