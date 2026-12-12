"""Train the first TamperVision pixel-level localization model."""

from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

import numpy as np
import torch
from torch.utils.data import DataLoader


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ai.data import IMD2020Dataset, IMD2020PatchDataset, create_dataloader  # noqa: E402
from ai.models import (  # noqa: E402
    ForensicMobileNetTamperSegmenter,
    MobileNetTamperSegmenter,
    TamperUNet,
)
from ai.training import (  # noqa: E402
    balanced_epoch_sampler,
    save_checkpoint,
    source_balanced_epoch_sampler,
    train_segmenter_epoch,
    validate_segmenter,
)


DEFAULT_SPLIT_ROOT = PROJECT_ROOT / "dataset" / "splits" / "imd2020_cycle2_diverse"
DEFAULT_CHECKPOINT_DIR = PROJECT_ROOT / "outputs" / "checkpoints" / "segmenter_unet"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split-root", type=Path, default=DEFAULT_SPLIT_ROOT)
    parser.add_argument("--checkpoint-dir", type=Path, default=DEFAULT_CHECKPOINT_DIR)
    parser.add_argument("--epochs", type=int, default=12)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--image-size", type=int, default=128)
    parser.add_argument("--base-channels", type=int, default=16)
    parser.add_argument(
        "--model",
        choices=("compact-unet", "mobilenet-unet", "forensic-mobilenet-unet"),
        default="compact-unet",
    )
    parser.add_argument("--fine-tune-encoder", action="store_true")
    parser.add_argument(
        "--unfreeze-last-blocks",
        type=int,
        default=0,
        help="Train only the last N MobileNet encoder blocks.",
    )
    parser.add_argument(
        "--input-mode",
        choices=("rgb", "residual"),
        default="rgb",
        help="Input seen by the MobileNet encoder.",
    )
    parser.add_argument("--initialize-from", type=Path)
    parser.add_argument(
        "--resume",
        type=Path,
        help="Resume the complete training state from a previous checkpoint.",
    )
    parser.add_argument("--learning-rate", type=float, default=0.001)
    parser.add_argument("--positive-pixel-weight", type=float, default=8.0)
    parser.add_argument("--threshold", type=float, default=0.5)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--early-stopping-patience", type=int, default=4)
    parser.add_argument(
        "--balanced-samples-per-class",
        type=int,
        help="Cap each class in a balanced epoch and rotate subsets between epochs.",
    )
    parser.add_argument(
        "--source-balanced",
        action="store_true",
        help="Temper dataset-source imbalance inside each label class.",
    )
    parser.add_argument(
        "--source-temperature",
        type=float,
        default=0.5,
        help="Source-size exponent used by source-balanced sampling.",
    )
    parser.add_argument("--max-train-batches", type=int)
    parser.add_argument("--max-validation-batches", type=int)
    parser.add_argument(
        "--patch-canvas-size",
        type=int,
        help="Train on detailed crops from a larger square canvas.",
    )
    parser.add_argument(
        "--positive-crop-probability",
        type=float,
        default=0.8,
        help="Chance that a manipulated training crop contains an edited pixel.",
    )
    args = parser.parse_args()
    if min(args.epochs, args.batch_size, args.image_size, args.base_channels) <= 0:
        parser.error("epochs, batch size, image size, and base channels must be positive")
    if args.learning_rate <= 0:
        parser.error("learning rate must be positive")
    if args.positive_pixel_weight <= 0:
        parser.error("positive pixel weight must be positive")
    if args.unfreeze_last_blocks < 0:
        parser.error("unfreeze-last-blocks cannot be negative")
    if args.balanced_samples_per_class is not None and args.balanced_samples_per_class <= 0:
        parser.error("--balanced-samples-per-class must be positive")
    if not 0.0 <= args.source_temperature <= 1.0:
        parser.error("--source-temperature must be between 0 and 1")
    if args.source_balanced and args.balanced_samples_per_class is None:
        parser.error("--source-balanced requires --balanced-samples-per-class")
    if args.fine_tune_encoder and args.unfreeze_last_blocks:
        parser.error("choose full encoder tuning or last-block tuning, not both")
    if not 0.0 < args.threshold < 1.0:
        parser.error("threshold must be between 0 and 1")
    if args.initialize_from and args.resume:
        parser.error("--initialize-from and --resume cannot be used together")
    if args.patch_canvas_size and args.patch_canvas_size < args.image_size:
        parser.error("--patch-canvas-size must be at least --image-size")
    if not 0.0 <= args.positive_crop_probability <= 1.0:
        parser.error("--positive-crop-probability must be between 0 and 1")
    return args


def main() -> None:
    args = parse_args()
    random.seed(args.seed)
    np.random.seed(args.seed)
    torch.manual_seed(args.seed)
    torch.hub.set_dir(str(PROJECT_ROOT / ".torch-cache"))
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    if args.patch_canvas_size:
        train_dataset = IMD2020PatchDataset(
            args.split_root / "train.csv",
            PROJECT_ROOT,
            patch_size=args.image_size,
            canvas_size=args.patch_canvas_size,
            positive_crop_probability=args.positive_crop_probability,
            forensic_augment=True,
        )
    else:
        train_dataset = IMD2020Dataset(
            args.split_root / "train.csv",
            PROJECT_ROOT,
            image_size=(args.image_size, args.image_size),
            forensic_augment=True,
        )
    sampler = (
        source_balanced_epoch_sampler(
            train_dataset,
            seed=args.seed,
            samples_per_class=args.balanced_samples_per_class,
            source_temperature=args.source_temperature,
        )
        if args.source_balanced
        else balanced_epoch_sampler(
            train_dataset,
            seed=args.seed,
            samples_per_class=args.balanced_samples_per_class,
        )
    )
    train_loader = DataLoader(
        train_dataset,
        batch_size=args.batch_size,
        sampler=sampler,
        num_workers=0,
    )
    validation_loader = create_dataloader(
        args.split_root / "validation.csv",
        PROJECT_ROOT,
        image_size=(args.image_size, args.image_size),
        batch_size=args.batch_size,
        shuffle=False,
        num_workers=0,
    )
    if args.model in {"mobilenet-unet", "forensic-mobilenet-unet"}:
        model_class = (
            ForensicMobileNetTamperSegmenter
            if args.model == "forensic-mobilenet-unet"
            else MobileNetTamperSegmenter
        )
        model = model_class(
            pretrained=args.initialize_from is None and args.resume is None,
            freeze_encoder=not args.fine_tune_encoder,
            unfreeze_last_blocks=args.unfreeze_last_blocks,
            input_mode=args.input_mode,
        ).to(device)
    else:
        if args.fine_tune_encoder:
            raise ValueError("--fine-tune-encoder applies only to mobilenet-unet")
        if args.unfreeze_last_blocks:
            raise ValueError("--unfreeze-last-blocks applies only to mobilenet-unet")
        model = TamperUNet(base_channels=args.base_channels).to(device)
    restoration_checkpoint = None
    if args.initialize_from:
        initialization = torch.load(
            args.initialize_from,
            map_location=device,
            weights_only=False,
        )
        source_model_name = initialization["model_name"]
        if source_model_name == type(model).__name__:
            model.load_state_dict(initialization["model_state_dict"])
        elif (
            isinstance(model, ForensicMobileNetTamperSegmenter)
            and source_model_name == "MobileNetTamperSegmenter"
        ):
            missing, unexpected = model.load_state_dict(
                initialization["model_state_dict"],
                strict=False,
            )
            if unexpected or any(
                not key.startswith("forensic_blocks.") for key in missing
            ):
                raise ValueError("Forensic initialization has incompatible weights")
            print("Initialized RGB encoder and decoder; forensic branch starts new.")
        else:
            raise ValueError("Initialization checkpoint model does not match")
        print(f"Initialized from: {args.initialize_from}")
    elif args.resume:
        restoration_checkpoint = torch.load(
            args.resume,
            map_location=device,
            weights_only=False,
        )
        if restoration_checkpoint["model_name"] != type(model).__name__:
            raise ValueError("Resume checkpoint model does not match")
        model.load_state_dict(restoration_checkpoint["model_state_dict"])
        print(f"Resuming from: {args.resume}")
    trainable_parameters = [
        parameter for parameter in model.parameters() if parameter.requires_grad
    ]
    optimizer = torch.optim.Adam(trainable_parameters, lr=args.learning_rate)
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(
        optimizer,
        mode="max",
        factor=0.5,
        patience=1,
    )
    limited = args.max_train_batches is not None or args.max_validation_batches is not None
    prefix = "smoke_" if limited else ""
    best_path = args.checkpoint_dir / f"{prefix}best_segmenter.pt"
    last_path = args.checkpoint_dir / f"{prefix}last_segmenter.pt"
    history_path = args.checkpoint_dir / f"{prefix}training_history.json"
    best_score = -1.0
    epochs_without_improvement = 0
    history: list[dict[str, object]] = []
    start_epoch = 1
    if restoration_checkpoint is not None:
        optimizer.load_state_dict(restoration_checkpoint["optimizer_state_dict"])
        scheduler.load_state_dict(restoration_checkpoint["scheduler_state_dict"])
        history = list(restoration_checkpoint.get("history", []))
        start_epoch = int(restoration_checkpoint["epoch"]) + 1
        best_score = float(restoration_checkpoint.get("best_localization_score", -1.0))
        epochs_without_improvement = int(
            restoration_checkpoint.get("epochs_without_improvement", 0)
        )
    configuration = {
        "split_root": str(args.split_root.resolve()),
        "image_size": args.image_size,
        "base_channels": args.base_channels,
        "model": args.model,
        "fine_tune_encoder": args.fine_tune_encoder,
        "unfreeze_last_blocks": args.unfreeze_last_blocks,
        "input_mode": args.input_mode,
        "initialized_from": str(args.initialize_from) if args.initialize_from else None,
        "resumed_from": str(args.resume) if args.resume else None,
        "learning_rate": args.learning_rate,
        "threshold": args.threshold,
        "loss": "0.5 BCEWithLogits + 0.5 soft Dice",
        "positive_pixel_weight": args.positive_pixel_weight,
        "sampler": (
            "source-balanced-epoch" if args.source_balanced else "balanced-epoch"
        ),
        "balanced_samples_per_class": args.balanced_samples_per_class,
        "source_temperature": args.source_temperature,
        "forensic_augment": True,
        "patch_canvas_size": args.patch_canvas_size,
        "positive_crop_probability": args.positive_crop_probability,
        "device": str(device),
        "limited_run": limited,
    }
    print(f"Device: {device}")
    print(f"Model parameters: {sum(parameter.numel() for parameter in model.parameters()):,}")
    print(f"Trainable parameters: {sum(parameter.numel() for parameter in trainable_parameters):,}")
    print(f"Samples per balanced epoch: {len(train_loader.sampler):,}")
    print(f"Positive pixel weight: {args.positive_pixel_weight:.2f}")
    if limited:
        print("SMOKE TEST: only limited batches will be processed.")
    if start_epoch > args.epochs:
        print(f"Checkpoint already reached epoch {start_epoch - 1} of {args.epochs}.")

    for epoch in range(start_epoch, args.epochs + 1):
        training = train_segmenter_epoch(
            model,
            train_loader,
            optimizer,
            device,
            args.positive_pixel_weight,
            max_batches=args.max_train_batches,
        )
        validation = validate_segmenter(
            model,
            validation_loader,
            device,
            args.positive_pixel_weight,
            threshold=args.threshold,
            max_batches=args.max_validation_batches,
        )
        score = float(validation["localization_score"])
        improved = score > best_score
        if improved:
            best_score = score
            epochs_without_improvement = 0
        else:
            epochs_without_improvement += 1
        scheduler.step(score)
        learning_rate = float(optimizer.param_groups[0]["lr"])
        result = {
            "epoch": epoch,
            "training": training,
            "validation": validation,
            "learning_rate": learning_rate,
        }
        history.append(result)
        checkpoint = {
            "epoch": epoch,
            "model_name": type(model).__name__,
            "model_state_dict": model.state_dict(),
            "optimizer_state_dict": optimizer.state_dict(),
            "scheduler_state_dict": scheduler.state_dict(),
            "configuration": configuration,
            "best_localization_score": best_score,
            "epochs_without_improvement": epochs_without_improvement,
            "validation_metrics": validation,
            "history": history,
        }
        save_checkpoint(last_path, checkpoint)
        if improved:
            save_checkpoint(best_path, checkpoint)
        history_path.parent.mkdir(parents=True, exist_ok=True)
        history_path.write_text(json.dumps(history, indent=2), encoding="utf-8")
        print(
            f"Epoch {epoch}/{args.epochs} | train loss {training['loss']:.4f} | "
            f"validation loss {validation['loss']:.4f} | "
            f"Dice {validation['manipulated_dice']:.4f} | "
            f"IoU {validation['manipulated_iou']:.4f} | "
            f"auth FP {validation['authentic_false_positive_rate']:.4f} | "
            f"score {score:.4f} | lr {learning_rate:.2e} | "
            f"best saved {'yes' if improved else 'no'}"
        )
        if (
            args.early_stopping_patience
            and epochs_without_improvement >= args.early_stopping_patience
        ):
            print("Early stopping: localization score stopped improving.")
            break

    print(f"Best checkpoint: {best_path}")
    print(f"History: {history_path}")


if __name__ == "__main__":
    main()
