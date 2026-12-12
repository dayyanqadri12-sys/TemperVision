"""Run the untrained classifier on one real batch without updating weights."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import torch
from torch import nn


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ai.data import create_dataloader  # noqa: E402
from ai.models import MobileNetTamperClassifier, SimpleTamperClassifier  # noqa: E402


DEFAULT_TRAIN_CSV = (
    PROJECT_ROOT / "dataset" / "splits" / "imd2020" / "train.csv"
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch-size", type=int, default=4)
    parser.add_argument("--image-size", type=int, default=256)
    parser.add_argument(
        "--model",
        choices=("simple-cnn", "mobilenet-v3-small"),
        default="simple-cnn",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    torch.manual_seed(42)
    torch.hub.set_dir(str(PROJECT_ROOT / ".torch-cache"))

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    loader = create_dataloader(
        csv_path=DEFAULT_TRAIN_CSV,
        project_root=PROJECT_ROOT,
        image_size=(args.image_size, args.image_size),
        batch_size=args.batch_size,
        shuffle=False,
        num_workers=0,
    )
    batch = next(iter(loader))
    images = batch["image"].to(device)
    labels = batch["label"].to(device)

    if args.model == "mobilenet-v3-small":
        model = MobileNetTamperClassifier(
            pretrained=True,
            freeze_backbone=True,
        ).to(device)
    else:
        model = SimpleTamperClassifier().to(device)
    loss_function = nn.BCEWithLogitsLoss()

    model.eval()
    with torch.no_grad():
        logits = model(images)
        probabilities = torch.sigmoid(logits)
        dry_run_loss = loss_function(logits, labels.float())

    expected_shape = (images.shape[0],)
    if tuple(logits.shape) != expected_shape:
        raise RuntimeError(
            f"Expected logit shape {expected_shape}, received {tuple(logits.shape)}"
        )
    if not torch.isfinite(logits).all():
        raise RuntimeError("Classifier produced a non-finite logit")

    total_parameters = sum(parameter.numel() for parameter in model.parameters())
    trainable_parameters = sum(
        parameter.numel() for parameter in model.parameters() if parameter.requires_grad
    )

    print(f"Model: {type(model).__name__}")
    print("IMPORTANT: these probabilities are random because the model is untrained.")
    print(f"Device: {device}")
    print(f"Total parameters: {total_parameters:,}")
    print(f"Trainable parameters: {trainable_parameters:,}")
    print(f"Input batch shape: {tuple(images.shape)}")
    print(f"Output logit shape: {tuple(logits.shape)}")
    print(f"Ground-truth labels: {labels.cpu().tolist()}")
    print(
        "Random untrained probabilities: "
        f"{[round(value, 4) for value in probabilities.cpu().tolist()]}"
    )
    print(f"Dry-run BCE loss: {dry_run_loss.item():.4f}")
    print("Forward-pass status: PASS")


if __name__ == "__main__":
    main()
