"""Tune an equal-weight classifier ensemble using validation data only."""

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
from scripts.tune_classifier_threshold import metrics_at_threshold  # noqa: E402


DEFAULT_SPLIT_ROOT = PROJECT_ROOT / "dataset" / "splits" / "imd2020"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoints", type=Path, nargs="+", required=True)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument(
        "--weight-step",
        type=float,
        help="Search non-negative ensemble weights at this interval (for example 0.1).",
    )
    parser.add_argument("--min-recall", type=float, default=0.0)
    parser.add_argument("--min-specificity", type=float, default=0.0)
    parser.add_argument(
        "--output",
        type=Path,
        default=(
            PROJECT_ROOT
            / "outputs"
            / "checkpoints"
            / "classifier_ensemble"
            / "threshold_analysis.json"
        ),
    )
    args = parser.parse_args()
    if len(args.checkpoints) < 2:
        parser.error("An ensemble requires at least two checkpoints")
    if args.weight_step is not None and not 0.0 < args.weight_step <= 0.5:
        parser.error("--weight-step must be greater than 0 and at most 0.5")
    if not 0.0 <= args.min_recall <= 1.0:
        parser.error("--min-recall must be between 0 and 1")
    if not 0.0 <= args.min_specificity <= 1.0:
        parser.error("--min-specificity must be between 0 and 1")
    return args


def build_model(checkpoint: dict[str, object]) -> torch.nn.Module:
    return build_classifier_from_checkpoint(checkpoint)  # type: ignore[arg-type]


def integer_compositions(total: int, parts: int) -> list[list[int]]:
    """Return all non-negative integer lists of length parts that sum to total."""

    if parts == 1:
        return [[total]]
    combinations: list[list[int]] = []
    for first in range(total + 1):
        for remainder in integer_compositions(total - first, parts - 1):
            combinations.append([first, *remainder])
    return combinations


def candidate_weights(model_count: int, step: float | None) -> list[list[float]]:
    if step is None:
        return [[1.0 / model_count] * model_count]
    divisions = round(1.0 / step)
    if abs(divisions * step - 1.0) > 1e-9:
        raise ValueError("--weight-step must divide 1.0 exactly")
    return [
        [value / divisions for value in composition]
        for composition in integer_compositions(divisions, model_count)
    ]


def main() -> None:
    args = parse_args()
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    checkpoint_paths = [path.resolve() for path in args.checkpoints]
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
    split_root = Path(split_roots.pop())
    validation_csv = split_root / "validation.csv"
    loader = create_dataloader(
        validation_csv,
        PROJECT_ROOT,
        image_size=(image_size, image_size),
        batch_size=args.batch_size,
        shuffle=False,
        num_workers=0,
    )
    models = [build_model(checkpoint).to(device).eval() for checkpoint in checkpoints]

    model_probability_batches: list[list[torch.Tensor]] = [
        [] for _ in models
    ]
    label_batches: list[torch.Tensor] = []
    with torch.no_grad():
        for batch in loader:
            images = batch["image"].to(device)
            for index, model in enumerate(models):
                model_probability_batches[index].append(
                    torch.sigmoid(model(images)).cpu()
                )
            label_batches.append(batch["label"].cpu())

    model_probabilities = [
        torch.cat(probability_batches)
        for probability_batches in model_probability_batches
    ]
    labels = torch.cat(label_batches)
    weight_candidates = candidate_weights(len(models), args.weight_step)
    weight_results: list[dict[str, object]] = []
    for weights in weight_candidates:
        probabilities = sum(
            probability * weight
            for probability, weight in zip(model_probabilities, weights, strict=True)
        )
        thresholds = sorted(
            {0.0, 1.0, *(float(value) for value in torch.unique(probabilities))}
        )
        results = [
            metrics_at_threshold(probabilities, labels, value)
            for value in thresholds
        ]
        constrained_results = [
            result
            for result in results
            if result["recall"] >= args.min_recall
            and result["specificity"] >= args.min_specificity
        ]
        weight_results.append(
            {
                "weights": weights,
                "probabilities": probabilities,
                "thresholds": thresholds,
                "best_macro_f1": max(
                    results,
                    key=lambda result: result["macro_f1"],
                ),
                "best_balanced_accuracy": max(
                    results,
                    key=lambda result: result["balanced_accuracy"],
                ),
                "best_constrained": (
                    max(
                        constrained_results,
                        key=lambda result: result["macro_f1"],
                    )
                    if constrained_results
                    else None
                ),
            }
        )
    constrained_weight_results = [
        result for result in weight_results if result["best_constrained"] is not None
    ]
    constraints_requested = args.min_recall > 0.0 or args.min_specificity > 0.0
    if constraints_requested and constrained_weight_results:
        selected = max(
            constrained_weight_results,
            key=lambda result: result["best_constrained"]["macro_f1"],  # type: ignore[index]
        )
        selected_metrics = selected["best_constrained"]
        selection_rule = (
            "maximum validation macro_f1 subject to recall and specificity floors"
        )
    else:
        selected = max(
            weight_results,
            key=lambda result: result["best_macro_f1"]["macro_f1"],  # type: ignore[index]
        )
        selected_metrics = selected["best_macro_f1"]
        selection_rule = "maximum validation macro_f1"
    selected_probabilities = selected["probabilities"]
    selected_weights = selected["weights"]
    best_macro_f1 = selected["best_macro_f1"]
    best_balanced_accuracy = selected["best_balanced_accuracy"]
    report = {
        "ensemble": "weighted probability average",
        "checkpoints": [str(path) for path in checkpoint_paths],
        "weights": selected_weights,
        "weight_step": args.weight_step,
        "weight_candidates": len(weight_candidates),
        "minimum_recall": args.min_recall,
        "minimum_specificity": args.min_specificity,
        "validation_csv": str(validation_csv.resolve()),
        "validation_samples": labels.numel(),
        "threshold_candidates": len(selected["thresholds"]),
        "threshold_search": "all unique validation probability boundaries",
        "default_threshold": metrics_at_threshold(
            selected_probabilities,  # type: ignore[arg-type]
            labels,
            0.5,
        ),
        "best_macro_f1_threshold": best_macro_f1,
        "best_balanced_accuracy_threshold": best_balanced_accuracy,
        "best_constrained_threshold": selected.get("best_constrained"),
        "selected_validation_metrics": selected_metrics,
        "selected_threshold": selected_metrics["threshold"],
        "selection_rule": selection_rule,
        "test_set_used": False,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    print(f"Ensemble threshold report: {args.output}")


if __name__ == "__main__":
    main()
