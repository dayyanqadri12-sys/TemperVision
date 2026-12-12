"""Tune the segmentation mask threshold using validation data only."""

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
from ai.models import (  # noqa: E402
    ForensicMobileNetTamperSegmenter,
    MobileNetTamperSegmenter,
    TamperUNet,
)


DEFAULT_CHECKPOINT = (
    PROJECT_ROOT / "outputs" / "checkpoints" / "segmenter_unet_baseline" / "best_segmenter.pt"
)


def metrics_at_threshold(
    probabilities: torch.Tensor,
    targets: torch.Tensor,
    labels: torch.Tensor,
    threshold: float,
) -> dict[str, float | int]:
    predictions = probabilities >= threshold
    manipulated = labels == 1
    authentic = labels == 0
    manipulated_predictions = predictions[manipulated]
    manipulated_targets = targets[manipulated]
    dimensions = (1, 2, 3)
    intersections = (manipulated_predictions & manipulated_targets).sum(dim=dimensions)
    predicted_pixels = manipulated_predictions.sum(dim=dimensions)
    target_pixels = manipulated_targets.sum(dim=dimensions)
    unions = predicted_pixels + target_pixels - intersections
    dice = (2.0 * intersections.float()) / (predicted_pixels + target_pixels).clamp_min(1)
    iou = intersections.float() / unions.clamp_min(1)
    authentic_false_positive_rate = (
        predictions[authentic].float().mean().item() if authentic.any() else 0.0
    )
    total_true_positive = int(intersections.sum().item())
    total_false_positive = int(
        (manipulated_predictions & ~manipulated_targets).sum().item()
    )
    total_false_negative = int(
        (~manipulated_predictions & manipulated_targets).sum().item()
    )
    precision_denominator = total_true_positive + total_false_positive
    recall_denominator = total_true_positive + total_false_negative
    edited_percent_error = (
        (
            manipulated_predictions.float().mean(dim=dimensions)
            - manipulated_targets.float().mean(dim=dimensions)
        )
        .abs()
        .mean()
        .item()
        * 100.0
    )
    mean_dice = dice.mean().item()
    authentic_clean_score = 1.0 - authentic_false_positive_rate
    return {
        "threshold": threshold,
        "manipulated_dice": mean_dice,
        "manipulated_iou": iou.mean().item(),
        "pixel_precision": (
            total_true_positive / precision_denominator if precision_denominator else 0.0
        ),
        "pixel_recall": (
            total_true_positive / recall_denominator if recall_denominator else 0.0
        ),
        "authentic_false_positive_rate": authentic_false_positive_rate,
        "authentic_clean_score": authentic_clean_score,
        "edited_percent_mae": edited_percent_error,
        "localization_score": 0.8 * mean_dice + 0.2 * authentic_clean_score,
        "manipulated_samples": int(manipulated.sum().item()),
        "authentic_samples": int(authentic.sum().item()),
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", type=Path, default=DEFAULT_CHECKPOINT)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--max-authentic-fp", type=float, default=0.10)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if not 0.0 <= args.max_authentic_fp <= 1.0:
        parser.error("--max-authentic-fp must be between 0 and 1")
    return args


def main() -> None:
    args = parse_args()
    checkpoint_path = args.checkpoint.resolve()
    output = args.output or checkpoint_path.parent / "threshold_analysis.json"
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    checkpoint = torch.load(checkpoint_path, map_location=device, weights_only=False)
    configuration = checkpoint["configuration"]
    if checkpoint["model_name"] == "MobileNetTamperSegmenter":
        model = MobileNetTamperSegmenter(
            pretrained=False,
            freeze_encoder=not configuration.get("fine_tune_encoder", False),
            unfreeze_last_blocks=int(configuration.get("unfreeze_last_blocks", 0)),
            input_mode=str(configuration.get("input_mode", "rgb")),
        )
    elif checkpoint["model_name"] == "ForensicMobileNetTamperSegmenter":
        model = ForensicMobileNetTamperSegmenter(
            pretrained=False,
            freeze_encoder=not configuration.get("fine_tune_encoder", False),
            unfreeze_last_blocks=int(configuration.get("unfreeze_last_blocks", 0)),
            input_mode=str(configuration.get("input_mode", "rgb")),
        )
    elif checkpoint["model_name"] == "TamperUNet":
        model = TamperUNet(base_channels=int(configuration["base_channels"]))
    else:
        raise ValueError(f"Unsupported segmenter: {checkpoint['model_name']}")
    model.load_state_dict(checkpoint["model_state_dict"])
    model.to(device).eval()
    split_root = Path(configuration["split_root"])
    image_size = int(configuration["image_size"])
    loader = create_dataloader(
        split_root / "validation.csv",
        PROJECT_ROOT,
        image_size=(image_size, image_size),
        batch_size=args.batch_size,
        shuffle=False,
        num_workers=0,
    )

    probability_batches: list[torch.Tensor] = []
    target_batches: list[torch.Tensor] = []
    label_batches: list[torch.Tensor] = []
    with torch.no_grad():
        for batch in loader:
            logits = model(batch["image"].to(device))
            probability_batches.append(torch.sigmoid(logits).cpu())
            target_batches.append((batch["mask"] >= 0.5).cpu())
            label_batches.append(batch["label"].cpu())
    probabilities = torch.cat(probability_batches)
    targets = torch.cat(target_batches)
    labels = torch.cat(label_batches)
    thresholds = [value / 1000.0 for value in range(100, 901, 25)]
    results = [
        metrics_at_threshold(probabilities, targets, labels, threshold)
        for threshold in thresholds
    ]
    best_dice = max(results, key=lambda result: result["manipulated_dice"])
    best_score = max(results, key=lambda result: result["localization_score"])
    constrained = [
        result
        for result in results
        if result["authentic_false_positive_rate"] <= args.max_authentic_fp
    ]
    selected = (
        max(constrained, key=lambda result: result["manipulated_dice"])
        if constrained
        else best_score
    )
    report = {
        "checkpoint": str(checkpoint_path),
        "checkpoint_epoch": checkpoint["epoch"],
        "validation_csv": str((split_root / "validation.csv").resolve()),
        "validation_samples": labels.numel(),
        "threshold_candidates": len(thresholds),
        "maximum_authentic_false_positive_rate": args.max_authentic_fp,
        "default_threshold": metrics_at_threshold(
            probabilities,
            targets,
            labels,
            0.5,
        ),
        "best_dice_threshold": best_dice,
        "best_localization_score_threshold": best_score,
        "selected_validation_metrics": selected,
        "selected_threshold": selected["threshold"],
        "selection_rule": (
            "maximum manipulated Dice subject to authentic false-positive-area limit"
            if constrained
            else "maximum localization score; no threshold met the false-positive limit"
        ),
        "test_set_used": False,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    print(f"Segmentation threshold report: {output}")


if __name__ == "__main__":
    main()
