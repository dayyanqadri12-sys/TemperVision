"""Measure TamperVision errors by dataset without changing model weights.

This script loads the selected classifier and localizer thresholds, records one
prediction per manifest row, and summarizes the cases that deserve attention
in the next training cycle.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any

import torch


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ai.data import create_dataloader  # noqa: E402
from ai.inference.ensemble_classifier import TamperVisionEnsemble  # noqa: E402
from ai.inference.tamper_localizer import build_segmenter  # noqa: E402
from scripts.tune_classifier_threshold import (  # noqa: E402
    metrics_at_threshold as classifier_metrics,
)
from scripts.tune_segmenter_threshold import (  # noqa: E402
    metrics_at_threshold as localization_metrics,
)


DEFAULT_MANIFEST = (
    PROJECT_ROOT / "dataset" / "splits" / "multidataset_v2" / "validation.csv"
)
DEFAULT_CLASSIFIER_REPORT = (
    PROJECT_ROOT
    / "outputs"
    / "checkpoints"
    / "classifier_multidataset_v3_forensic"
    / "ensemble_compatible_report.json"
)
DEFAULT_LOCALIZER_REPORT = (
    PROJECT_ROOT
    / "outputs"
    / "checkpoints"
    / "segmenter_multidataset_v3_highres320"
    / "threshold_analysis.json"
)
DEFAULT_OUTPUT_DIR = PROJECT_ROOT / "outputs" / "error_analysis" / "v3_validation"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument(
        "--classifier-threshold-report",
        type=Path,
        default=DEFAULT_CLASSIFIER_REPORT,
    )
    parser.add_argument(
        "--localizer-threshold-report",
        type=Path,
        default=DEFAULT_LOCALIZER_REPORT,
    )
    parser.add_argument("--batch-size", type=int, default=4)
    parser.add_argument("--top-k", type=int, default=25)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    args = parser.parse_args()
    if args.batch_size <= 0:
        parser.error("--batch-size must be positive")
    if args.top_k <= 0:
        parser.error("--top-k must be positive")
    return args


def load_manifest(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as csv_file:
        rows = list(csv.DictReader(csv_file))
    if not rows:
        raise ValueError(f"Manifest is empty: {path}")
    required = {"sample_id", "image_path", "mask_path", "label", "dataset"}
    missing = required - set(rows[0])
    if missing:
        raise ValueError(f"Manifest is missing columns: {sorted(missing)}")
    return rows


def load_classifier_predictions(
    report_path: Path,
    manifest_path: Path,
    batch_size: int,
    device: torch.device,
) -> tuple[TamperVisionEnsemble, torch.Tensor, torch.Tensor]:
    classifier = TamperVisionEnsemble(report_path, device=device)
    loader = create_dataloader(
        manifest_path,
        PROJECT_ROOT,
        image_size=(classifier.image_size, classifier.image_size),
        batch_size=batch_size,
        shuffle=False,
        num_workers=0,
    )
    probability_batches: list[torch.Tensor] = []
    label_batches: list[torch.Tensor] = []
    with torch.no_grad():
        for batch in loader:
            images = batch["image"].to(device)
            probabilities = sum(
                torch.sigmoid(model(images)) * weight
                for model, weight in zip(
                    classifier.models,
                    classifier.weights,
                    strict=True,
                )
            )
            probability_batches.append(probabilities.cpu())
            label_batches.append(batch["label"].cpu())
    return classifier, torch.cat(probability_batches), torch.cat(label_batches)


def load_localizer_predictions(
    report_path: Path,
    manifest_path: Path,
    batch_size: int,
    device: torch.device,
) -> tuple[dict[str, Any], torch.Tensor, torch.Tensor, torch.Tensor]:
    threshold_report = json.loads(report_path.read_text(encoding="utf-8"))
    checkpoint_path = Path(threshold_report["checkpoint"]).resolve()
    checkpoint = torch.load(
        checkpoint_path,
        map_location=device,
        weights_only=False,
    )
    model = build_segmenter(checkpoint).to(device).eval()
    image_size = int(checkpoint["configuration"]["image_size"])
    loader = create_dataloader(
        manifest_path,
        PROJECT_ROOT,
        image_size=(image_size, image_size),
        batch_size=batch_size,
        shuffle=False,
        num_workers=0,
    )
    probability_batches: list[torch.Tensor] = []
    target_batches: list[torch.Tensor] = []
    label_batches: list[torch.Tensor] = []
    with torch.no_grad():
        for batch in loader:
            probability_batches.append(
                torch.sigmoid(model(batch["image"].to(device))).cpu()
            )
            target_batches.append((batch["mask"] >= 0.5).cpu())
            label_batches.append(batch["label"].cpu())
    model_details = {
        "checkpoint": str(checkpoint_path),
        "checkpoint_epoch": int(checkpoint["epoch"]),
        "image_size": image_size,
        "threshold": float(threshold_report["selected_threshold"]),
        "threshold_report": str(report_path),
    }
    return (
        model_details,
        torch.cat(probability_batches),
        torch.cat(target_batches),
        torch.cat(label_batches),
    )


def safe_classifier_metrics(
    probabilities: torch.Tensor,
    labels: torch.Tensor,
    threshold: float,
) -> dict[str, float | int | None]:
    metrics = classifier_metrics(probabilities, labels, threshold)
    metrics["authentic_samples"] = int((labels == 0).sum().item())
    metrics["manipulated_samples"] = int((labels == 1).sum().item())
    return metrics


def sample_localization_values(
    probabilities: torch.Tensor,
    targets: torch.Tensor,
    labels: torch.Tensor,
    threshold: float,
) -> list[dict[str, float | None]]:
    predictions = probabilities >= threshold
    values: list[dict[str, float | None]] = []
    for index in range(labels.numel()):
        prediction = predictions[index]
        target = targets[index]
        predicted_percent = float(prediction.float().mean().item() * 100.0)
        target_percent = float(target.float().mean().item() * 100.0)
        if int(labels[index].item()) == 1:
            intersection = int((prediction & target).sum().item())
            prediction_pixels = int(prediction.sum().item())
            target_pixels = int(target.sum().item())
            union = prediction_pixels + target_pixels - intersection
            denominator = prediction_pixels + target_pixels
            dice = 2.0 * intersection / denominator if denominator else 1.0
            iou = intersection / union if union else 1.0
            false_positive_area = None
        else:
            dice = None
            iou = None
            false_positive_area = predicted_percent
        values.append(
            {
                "localizer_dice": dice,
                "localizer_iou": iou,
                "predicted_edited_percent": predicted_percent,
                "target_edited_percent": target_percent,
                "edited_percent_error": abs(predicted_percent - target_percent),
                "authentic_false_positive_percent": false_positive_area,
            }
        )
    return values


def selected_fields(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "sample_id": row["sample_id"],
        "dataset": row["dataset"],
        "label_name": row["label_name"],
        "image_path": row["image_path"],
        "manipulated_probability": row["manipulated_probability"],
        "localizer_dice": row["localizer_dice"],
        "authentic_false_positive_percent": row[
            "authentic_false_positive_percent"
        ],
        "predicted_edited_percent": row["predicted_edited_percent"],
        "target_edited_percent": row["target_edited_percent"],
    }


def main() -> None:
    args = parse_args()
    manifest_path = args.manifest.resolve()
    classifier_report_path = args.classifier_threshold_report.resolve()
    localizer_report_path = args.localizer_threshold_report.resolve()
    output_dir = args.output_dir.resolve()
    rows = load_manifest(manifest_path)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    classifier, classifier_probabilities, classifier_labels = (
        load_classifier_predictions(
            classifier_report_path,
            manifest_path,
            args.batch_size,
            device,
        )
    )
    (
        localizer_details,
        localizer_probabilities,
        targets,
        localizer_labels,
    ) = load_localizer_predictions(
        localizer_report_path,
        manifest_path,
        args.batch_size,
        device,
    )
    if not torch.equal(classifier_labels, localizer_labels):
        raise ValueError("Classifier and localizer row order differs")
    if len(rows) != classifier_labels.numel():
        raise ValueError("Manifest and prediction counts differ")

    classifier_threshold = float(classifier.threshold)
    localizer_threshold = float(localizer_details["threshold"])
    classifier_predictions = classifier_probabilities >= classifier_threshold
    localization_values = sample_localization_values(
        localizer_probabilities,
        targets,
        classifier_labels,
        localizer_threshold,
    )

    prediction_rows: list[dict[str, Any]] = []
    for index, manifest_row in enumerate(rows):
        label = int(manifest_row["label"])
        probability = float(classifier_probabilities[index].item())
        prediction = int(classifier_predictions[index].item())
        prediction_rows.append(
            {
                **manifest_row,
                "label_name": "manipulated" if label else "authentic",
                "predicted_label": prediction,
                "predicted_label_name": (
                    "manipulated" if prediction else "authentic"
                ),
                "manipulated_probability": probability,
                "classifier_correct": prediction == label,
                **localization_values[index],
            }
        )

    per_dataset: dict[str, dict[str, Any]] = {}
    for dataset_name in sorted({row["dataset"] for row in prediction_rows}):
        indices = [
            index
            for index, row in enumerate(prediction_rows)
            if row["dataset"] == dataset_name
        ]
        index_tensor = torch.tensor(indices, dtype=torch.long)
        per_dataset[dataset_name] = {
            "samples": len(indices),
            "classifier": safe_classifier_metrics(
                classifier_probabilities[index_tensor],
                classifier_labels[index_tensor],
                classifier_threshold,
            ),
            "localizer": localization_metrics(
                localizer_probabilities[index_tensor],
                targets[index_tensor],
                classifier_labels[index_tensor],
                localizer_threshold,
            ),
        }

    false_positives = sorted(
        (
            row
            for row in prediction_rows
            if int(row["label"]) == 0 and row["predicted_label"] == 1
        ),
        key=lambda row: row["manipulated_probability"],
        reverse=True,
    )[: args.top_k]
    false_negatives = sorted(
        (
            row
            for row in prediction_rows
            if int(row["label"]) == 1 and row["predicted_label"] == 0
        ),
        key=lambda row: row["manipulated_probability"],
    )[: args.top_k]
    worst_manipulated_heatmaps = sorted(
        (row for row in prediction_rows if int(row["label"]) == 1),
        key=lambda row: row["localizer_dice"],
    )[: args.top_k]
    worst_authentic_heatmaps = sorted(
        (row for row in prediction_rows if int(row["label"]) == 0),
        key=lambda row: row["authentic_false_positive_percent"],
        reverse=True,
    )[: args.top_k]

    report = {
        "purpose": "validation error analysis; no weights or thresholds changed",
        "manifest": str(manifest_path),
        "device": str(device),
        "samples": len(rows),
        "classifier": {
            "threshold_report": str(classifier_report_path),
            "threshold": classifier_threshold,
            "metrics": safe_classifier_metrics(
                classifier_probabilities,
                classifier_labels,
                classifier_threshold,
            ),
        },
        "localizer": {
            **localizer_details,
            "metrics": localization_metrics(
                localizer_probabilities,
                targets,
                classifier_labels,
                localizer_threshold,
            ),
        },
        "per_dataset": per_dataset,
        "top_errors": {
            "classifier_false_positives": [
                selected_fields(row) for row in false_positives
            ],
            "classifier_false_negatives": [
                selected_fields(row) for row in false_negatives
            ],
            "worst_manipulated_heatmaps": [
                selected_fields(row) for row in worst_manipulated_heatmaps
            ],
            "worst_authentic_heatmaps": [
                selected_fields(row) for row in worst_authentic_heatmaps
            ],
        },
    }

    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "error_analysis.json"
    csv_path = output_dir / "predictions.csv"
    json_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    with csv_path.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=list(prediction_rows[0]))
        writer.writeheader()
        writer.writerows(prediction_rows)

    print(
        json.dumps(
            {
                "device": str(device),
                "samples": len(rows),
                "per_dataset": per_dataset,
                "error_analysis": str(json_path),
                "predictions": str(csv_path),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
