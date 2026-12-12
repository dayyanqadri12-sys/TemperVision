"""Evaluate one frozen classifier once on its locked test split."""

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
from ai.training import validate_classifier  # noqa: E402


DEFAULT_CHECKPOINT = (
    PROJECT_ROOT
    / "outputs"
    / "checkpoints"
    / "classifier_mobilenet_balanced"
    / "best_classifier.pt"
)
DEFAULT_SPLIT_ROOT = PROJECT_ROOT / "dataset" / "splits" / "imd2020"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", type=Path, default=DEFAULT_CHECKPOINT)
    parser.add_argument("--threshold-report", type=Path)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--output", type=Path)
    parser.add_argument(
        "--confirm-final",
        action="store_true",
        help="Required guard confirming model and threshold are frozen.",
    )
    args = parser.parse_args()
    if not args.confirm_final:
        parser.error("--confirm-final is required before opening the locked test split")
    return args


def load_model(checkpoint: dict[str, object]) -> torch.nn.Module:
    return build_classifier_from_checkpoint(checkpoint)  # type: ignore[arg-type]


def main() -> None:
    args = parse_args()
    checkpoint_path = args.checkpoint.resolve()
    threshold_report_path = (
        args.threshold_report.resolve()
        if args.threshold_report
        else checkpoint_path.parent / "threshold_analysis.json"
    )
    output_path = args.output or checkpoint_path.parent / "test_evaluation.json"

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    checkpoint = torch.load(checkpoint_path, map_location=device, weights_only=False)
    configuration = checkpoint["configuration"]
    threshold_report = json.loads(threshold_report_path.read_text(encoding="utf-8"))
    if Path(threshold_report["checkpoint"]).resolve() != checkpoint_path:
        raise ValueError("Threshold report belongs to a different checkpoint")

    threshold = float(threshold_report["selected_threshold"])
    split_root = Path(configuration.get("split_root", DEFAULT_SPLIT_ROOT))
    test_csv = split_root / "test.csv"
    model = load_model(checkpoint).to(device).eval()
    loader = create_dataloader(
        test_csv,
        PROJECT_ROOT,
        image_size=(configuration["image_size"], configuration["image_size"]),
        batch_size=args.batch_size,
        shuffle=False,
        num_workers=0,
    )
    metrics = validate_classifier(model, loader, device, threshold=threshold)
    report = {
        "checkpoint": str(checkpoint_path),
        "checkpoint_epoch": checkpoint["epoch"],
        "test_csv": str(test_csv.resolve()),
        "threshold": threshold,
        "threshold_selected_using": "validation only",
        "metrics": metrics,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    print(f"Test report: {output_path}")


if __name__ == "__main__":
    main()
