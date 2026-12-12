"""Evaluate one validation-selected segmenter on the untouched test split."""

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
from ai.inference.tamper_localizer import build_segmenter  # noqa: E402
from scripts.tune_segmenter_threshold import metrics_at_threshold  # noqa: E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--threshold-report", type=Path, required=True)
    parser.add_argument("--batch-size", type=int, default=4)
    parser.add_argument("--output", type=Path)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    report_path = args.threshold_report.resolve()
    threshold_report = json.loads(report_path.read_text(encoding="utf-8"))
    checkpoint_path = Path(threshold_report["checkpoint"]).resolve()
    threshold = float(threshold_report["selected_threshold"])
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    checkpoint = torch.load(checkpoint_path, map_location=device, weights_only=False)
    configuration = checkpoint["configuration"]
    model = build_segmenter(checkpoint).to(device).eval()
    split_root = Path(configuration["split_root"])
    image_size = int(configuration["image_size"])
    test_csv = split_root / "test.csv"
    loader = create_dataloader(
        test_csv,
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
    metrics = metrics_at_threshold(probabilities, targets, labels, threshold)
    result = {
        "checkpoint": str(checkpoint_path),
        "checkpoint_epoch": int(checkpoint["epoch"]),
        "threshold_report": str(report_path),
        "threshold_source": "validation split",
        "test_csv": str(test_csv.resolve()),
        "test_samples": int(labels.numel()),
        "image_size": image_size,
        "metrics": metrics,
        "test_set_used": True,
    }
    output = args.output or checkpoint_path.parent / "test_evaluation.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    print(f"Test evaluation: {output}")


if __name__ == "__main__":
    main()
