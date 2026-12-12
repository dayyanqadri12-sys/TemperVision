"""Evaluate one frozen classifier ensemble on its locked test split."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import torch
from torch.nn import functional as F


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ai.data import create_dataloader  # noqa: E402
from scripts.tune_classifier_ensemble import build_model  # noqa: E402
from scripts.tune_classifier_threshold import metrics_at_threshold  # noqa: E402


DEFAULT_REPORT = (
    PROJECT_ROOT
    / "outputs"
    / "checkpoints"
    / "classifier_ensemble_weighted"
    / "threshold_analysis.json"
)
DEFAULT_SPLIT_ROOT = PROJECT_ROOT / "dataset" / "splits" / "imd2020"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--threshold-report", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--output", type=Path)
    parser.add_argument(
        "--confirm-final",
        action="store_true",
        help="Required guard confirming ensemble weights and threshold are frozen.",
    )
    args = parser.parse_args()
    if not args.confirm_final:
        parser.error("--confirm-final is required before opening the locked test split")
    return args


def validation_is_ready(report: dict[str, object]) -> bool:
    metrics = report.get(
        "selected_validation_metrics",
        report["best_macro_f1_threshold"],
    )
    if not isinstance(metrics, dict):
        return False
    return (
        float(metrics["macro_f1"]) >= 0.75
        and float(metrics["balanced_accuracy"]) >= 0.75
        and float(metrics["recall"]) >= 0.70
        and float(metrics["specificity"]) >= 0.70
    )


def main() -> None:
    args = parse_args()
    report_path = args.threshold_report.resolve()
    threshold_report = json.loads(report_path.read_text(encoding="utf-8"))
    if threshold_report.get("test_set_used") is not False:
        raise ValueError("Threshold report must be based on validation data only")
    if not validation_is_ready(threshold_report):
        raise ValueError("Ensemble has not passed the validation readiness criteria")

    checkpoint_paths = [Path(path) for path in threshold_report["checkpoints"]]
    weights = [float(value) for value in threshold_report["weights"]]
    if len(checkpoint_paths) != len(weights) or abs(sum(weights) - 1.0) > 1e-6:
        raise ValueError("Ensemble checkpoint weights are invalid")

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    checkpoints = [
        torch.load(path, map_location=device, weights_only=False)
        for path in checkpoint_paths
    ]
    configurations = [checkpoint["configuration"] for checkpoint in checkpoints]
    image_sizes = {int(configuration["image_size"]) for configuration in configurations}
    split_roots = {
        str(Path(configuration.get("split_root", DEFAULT_SPLIT_ROOT)).resolve())
        for configuration in configurations
    }
    if len(image_sizes) != 1 or len(split_roots) != 1:
        raise ValueError("All ensemble checkpoints must use the same image size and splits")

    image_size = image_sizes.pop()
    test_csv = Path(split_roots.pop()) / "test.csv"
    loader = create_dataloader(
        test_csv,
        PROJECT_ROOT,
        image_size=(image_size, image_size),
        batch_size=args.batch_size,
        shuffle=False,
        num_workers=0,
    )
    models = [build_model(checkpoint).to(device).eval() for checkpoint in checkpoints]
    probability_batches: list[torch.Tensor] = []
    label_batches: list[torch.Tensor] = []
    with torch.no_grad():
        for batch in loader:
            images = batch["image"].to(device)
            probabilities = sum(
                torch.sigmoid(model(images)) * weight
                for model, weight in zip(models, weights, strict=True)
            )
            probability_batches.append(probabilities.cpu())
            label_batches.append(batch["label"].cpu())

    probabilities = torch.cat(probability_batches)
    labels = torch.cat(label_batches)
    threshold = float(threshold_report["selected_threshold"])
    metrics = metrics_at_threshold(probabilities, labels, threshold)
    metrics["loss"] = float(F.binary_cross_entropy(probabilities, labels.float()))
    metrics["samples"] = labels.numel()

    output_path = args.output or report_path.parent / "test_evaluation.json"
    result = {
        "ensemble_threshold_report": str(report_path),
        "checkpoints": [str(path.resolve()) for path in checkpoint_paths],
        "weights": weights,
        "test_csv": str(test_csv.resolve()),
        "threshold": threshold,
        "threshold_selected_using": "validation only",
        "metrics": metrics,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    print(f"Ensemble test report: {output_path}")


if __name__ == "__main__":
    main()
