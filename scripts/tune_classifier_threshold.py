"""Select classifier decision thresholds using validation data only."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import torch


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ai.data import create_dataloader  # noqa: E402
from ai.models import build_classifier_from_checkpoint  # noqa: E402


DEFAULT_CHECKPOINT = (
    PROJECT_ROOT
    / "outputs"
    / "checkpoints"
    / "classifier_mobilenet"
    / "best_classifier.pt"
)
DEFAULT_SPLIT_ROOT = PROJECT_ROOT / "dataset" / "splits" / "imd2020"


def metrics_at_threshold(
    probabilities: torch.Tensor,
    labels: torch.Tensor,
    threshold: float,
) -> dict[str, float | int]:
    predictions = (probabilities >= threshold).long()
    true_positive = int(((predictions == 1) & (labels == 1)).sum().item())
    true_negative = int(((predictions == 0) & (labels == 0)).sum().item())
    false_positive = int(((predictions == 1) & (labels == 0)).sum().item())
    false_negative = int(((predictions == 0) & (labels == 1)).sum().item())

    sample_count = labels.numel()
    precision_denominator = true_positive + false_positive
    recall_denominator = true_positive + false_negative
    specificity_denominator = true_negative + false_positive
    authentic_precision_denominator = true_negative + false_negative

    precision = true_positive / precision_denominator if precision_denominator else 0.0
    recall = true_positive / recall_denominator if recall_denominator else 0.0
    specificity = (
        true_negative / specificity_denominator if specificity_denominator else 0.0
    )
    authentic_precision = (
        true_negative / authentic_precision_denominator
        if authentic_precision_denominator
        else 0.0
    )
    manipulated_f1_denominator = precision + recall
    authentic_f1_denominator = authentic_precision + specificity
    manipulated_f1 = (
        2.0 * precision * recall / manipulated_f1_denominator
        if manipulated_f1_denominator
        else 0.0
    )
    authentic_f1 = (
        2.0 * authentic_precision * specificity / authentic_f1_denominator
        if authentic_f1_denominator
        else 0.0
    )

    return {
        "threshold": threshold,
        "accuracy": (true_positive + true_negative) / sample_count,
        "precision": precision,
        "recall": recall,
        "specificity": specificity,
        "balanced_accuracy": (recall + specificity) / 2.0,
        "f1_manipulated": manipulated_f1,
        "f1_authentic": authentic_f1,
        "macro_f1": (manipulated_f1 + authentic_f1) / 2.0,
        "true_positive": true_positive,
        "true_negative": true_negative,
        "false_positive": false_positive,
        "false_negative": false_negative,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", type=Path, default=DEFAULT_CHECKPOINT)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--output", type=Path)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    checkpoint_path = args.checkpoint.resolve()
    output_path = args.output or checkpoint_path.parent / "threshold_analysis.json"
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    torch.hub.set_dir(str(PROJECT_ROOT / ".torch-cache"))

    checkpoint = torch.load(checkpoint_path, map_location=device, weights_only=False)
    configuration = checkpoint["configuration"]
    split_root = Path(configuration.get("split_root", DEFAULT_SPLIT_ROOT))
    model = build_classifier_from_checkpoint(checkpoint)
    model.to(device).eval()
    loader = create_dataloader(
        split_root / "validation.csv",
        PROJECT_ROOT,
        image_size=(configuration["image_size"], configuration["image_size"]),
        batch_size=args.batch_size,
        shuffle=False,
        num_workers=0,
    )

    probability_batches: list[torch.Tensor] = []
    label_batches: list[torch.Tensor] = []
    with torch.no_grad():
        for batch in loader:
            images = batch["image"].to(device)
            logits = model(images)
            probability_batches.append(torch.sigmoid(logits).cpu())
            label_batches.append(batch["label"].cpu())

    probabilities = torch.cat(probability_batches)
    labels = torch.cat(label_batches)
    # A prediction changes only when the threshold crosses one of the observed
    # validation probabilities. Searching every unique probability therefore
    # checks every distinct classification outcome without an arbitrary grid.
    thresholds = sorted(
        {0.0, 1.0, *(float(value) for value in torch.unique(probabilities))}
    )
    results = [metrics_at_threshold(probabilities, labels, value) for value in thresholds]
    default_result = metrics_at_threshold(probabilities, labels, 0.5)
    best_macro_f1 = max(results, key=lambda result: result["macro_f1"])
    best_balanced_accuracy = max(
        results,
        key=lambda result: result["balanced_accuracy"],
    )

    report = {
        "checkpoint": str(checkpoint_path),
        "checkpoint_epoch": checkpoint["epoch"],
        "validation_samples": labels.numel(),
        "validation_csv": str((split_root / "validation.csv").resolve()),
        "threshold_candidates": len(thresholds),
        "threshold_search": "all unique validation probability boundaries",
        "default_threshold": default_result,
        "best_macro_f1_threshold": best_macro_f1,
        "best_balanced_accuracy_threshold": best_balanced_accuracy,
        "selected_threshold": best_macro_f1["threshold"],
        "selection_rule": "maximum validation macro_f1",
        "test_set_used": False,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    print(json.dumps(report, indent=2))
    print(f"Threshold report: {output_path}")


if __name__ == "__main__":
    main()
