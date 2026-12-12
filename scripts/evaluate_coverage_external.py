"""Evaluate frozen TamperVision models on the external COVERAGE holdout."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import torch
from torch.nn import functional as functional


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
    PROJECT_ROOT
    / "dataset"
    / "external"
    / "coverage"
    / "coverage_external_holdout.csv"
)
DEFAULT_AUDIT = (
    PROJECT_ROOT / "dataset" / "external" / "coverage" / "coverage_audit.json"
)
DEFAULT_CLASSIFIER_REPORT = (
    PROJECT_ROOT
    / "outputs"
    / "checkpoints"
    / "cycle2_cross_arch_ensemble_final"
    / "threshold_analysis_constrained.json"
)
DEFAULT_LOCALIZER_REPORT = (
    PROJECT_ROOT
    / "outputs"
    / "checkpoints"
    / "segmenter_forensic_highres256"
    / "threshold_analysis.json"
)
DEFAULT_OUTPUT = (
    PROJECT_ROOT
    / "outputs"
    / "checkpoints"
    / "segmenter_forensic_highres256"
    / "coverage_external_evaluation.json"
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--audit", type=Path, default=DEFAULT_AUDIT)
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
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    manifest_path = args.manifest.resolve()
    audit_path = args.audit.resolve()
    classifier_report_path = args.classifier_threshold_report.resolve()
    localizer_report_path = args.localizer_threshold_report.resolve()
    audit = json.loads(audit_path.read_text(encoding="utf-8"))
    if audit.get("status") != "passed" or audit.get("rows") != 200:
        raise ValueError("COVERAGE audit must pass with exactly 200 rows")
    if "not used for training" not in str(audit.get("purpose", "")):
        raise ValueError("COVERAGE audit does not identify the data as an external holdout")

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    classifier = TamperVisionEnsemble(classifier_report_path, device=device)
    localizer_report = json.loads(localizer_report_path.read_text(encoding="utf-8"))
    localizer_checkpoint_path = Path(localizer_report["checkpoint"]).resolve()
    localizer_checkpoint = torch.load(
        localizer_checkpoint_path,
        map_location=device,
        weights_only=False,
    )
    localizer = build_segmenter(localizer_checkpoint).to(device).eval()
    localizer_image_size = int(localizer_checkpoint["configuration"]["image_size"])
    classifier_loader = create_dataloader(
        manifest_path,
        PROJECT_ROOT,
        image_size=(classifier.image_size, classifier.image_size),
        batch_size=args.batch_size,
        shuffle=False,
        num_workers=0,
    )
    localizer_loader = create_dataloader(
        manifest_path,
        PROJECT_ROOT,
        image_size=(localizer_image_size, localizer_image_size),
        batch_size=args.batch_size,
        shuffle=False,
        num_workers=0,
    )
    classifier_probability_batches: list[torch.Tensor] = []
    localizer_probability_batches: list[torch.Tensor] = []
    target_batches: list[torch.Tensor] = []
    classifier_label_batches: list[torch.Tensor] = []
    localizer_label_batches: list[torch.Tensor] = []
    with torch.no_grad():
        for batch in classifier_loader:
            images = batch["image"].to(device)
            classifier_probabilities = sum(
                torch.sigmoid(model(images)) * weight
                for model, weight in zip(
                    classifier.models,
                    classifier.weights,
                    strict=True,
                )
            )
            classifier_probability_batches.append(classifier_probabilities.cpu())
            classifier_label_batches.append(batch["label"].cpu())
        for batch in localizer_loader:
            images = batch["image"].to(device)
            localizer_probability_batches.append(
                torch.sigmoid(localizer(images)).cpu()
            )
            target_batches.append((batch["mask"] >= 0.5).cpu())
            localizer_label_batches.append(batch["label"].cpu())

    classifier_probabilities = torch.cat(classifier_probability_batches)
    localizer_probabilities = torch.cat(localizer_probability_batches)
    targets = torch.cat(target_batches)
    labels = torch.cat(classifier_label_batches)
    localizer_labels = torch.cat(localizer_label_batches)
    if not torch.equal(labels, localizer_labels):
        raise ValueError("Classifier and localizer loaders returned different row order")
    classifier_result = classifier_metrics(
        classifier_probabilities,
        labels,
        classifier.threshold,
    )
    classifier_result["binary_cross_entropy"] = float(
        functional.binary_cross_entropy(classifier_probabilities, labels.float())
    )
    localizer_threshold = float(localizer_report["selected_threshold"])
    localizer_result = localization_metrics(
        localizer_probabilities,
        targets,
        labels,
        localizer_threshold,
    )

    result = {
        "dataset": "COVERAGE",
        "evaluation_role": "external holdout",
        "package_note": audit["package_note"],
        "manifest": str(manifest_path),
        "audit": str(audit_path),
        "samples": int(labels.numel()),
        "authentic_samples": int((labels == 0).sum().item()),
        "manipulated_samples": int((labels == 1).sum().item()),
        "device": str(device),
        "thresholds_frozen_before_external_evaluation": True,
        "external_data_used_for_training": False,
        "external_data_used_for_threshold_selection": False,
        "classifier": {
            "threshold_report": str(classifier_report_path),
            "threshold_source": str(
                classifier.report.get("validation_csv", "validation split")
            ),
            "threshold": classifier.threshold,
            "model_count": len(classifier.models),
            "metrics": classifier_result,
        },
        "localizer": {
            "checkpoint": str(localizer_checkpoint_path),
            "checkpoint_epoch": int(localizer_checkpoint["epoch"]),
            "threshold_report": str(localizer_report_path),
            "threshold_source": str(
                localizer_report.get("validation_csv", "validation split")
            ),
            "threshold": localizer_threshold,
            "image_size": localizer_image_size,
            "metrics": localizer_result,
        },
    }
    output_path = args.output.resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    print(f"COVERAGE external evaluation: {output_path}")


if __name__ == "__main__":
    main()
