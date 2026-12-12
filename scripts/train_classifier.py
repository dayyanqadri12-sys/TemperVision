"""Train the baseline classifier with validation and checkpoint saving."""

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

from ai.data import IMD2020Dataset, create_dataloader  # noqa: E402
from ai.models import (  # noqa: E402
    EfficientNetTamperClassifier,
    ForensicEfficientNetTamperClassifier,
    MobileNetTamperClassifier,
    SimpleTamperClassifier,
)
from ai.training import (  # noqa: E402
    balanced_class_weights,
    balanced_epoch_sampler,
    balanced_sampler,
    class_counts,
    save_checkpoint,
    source_balanced_epoch_sampler,
    train_one_epoch,
    validate_classifier,
)


SPLIT_ROOT = PROJECT_ROOT / "dataset" / "splits" / "imd2020"
DEFAULT_CHECKPOINT_DIR = PROJECT_ROOT / "outputs" / "checkpoints" / "classifier"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--epochs", type=int, default=10)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--image-size", type=int, default=256)
    parser.add_argument(
        "--split-root",
        type=Path,
        default=SPLIT_ROOT,
        help="Folder containing train.csv, validation.csv, and test.csv.",
    )
    parser.add_argument(
        "--augment",
        action="store_true",
        help="Apply random horizontal and vertical flips to training images.",
    )
    parser.add_argument(
        "--forensic-augment",
        action="store_true",
        help="Add JPEG recompression, rotation, contrast, and sensor-noise simulation.",
    )
    parser.add_argument("--learning-rate", type=float, default=0.001)
    parser.add_argument(
        "--focal-gamma",
        type=float,
        default=0.0,
        help=(
            "Focus training on hard mistakes; 0 keeps ordinary BCE and "
            "2 is a common focal-loss experiment."
        ),
    )
    parser.add_argument(
        "--head-learning-rate",
        type=float,
        help=(
            "Optional separate learning rate for the forensic branch and "
            "classification head."
        ),
    )
    parser.add_argument(
        "--early-stopping-patience",
        type=int,
        default=0,
        help="Stop after this many non-improving epochs; 0 disables it.",
    )
    parser.add_argument(
        "--lr-reduction-patience",
        type=int,
        default=0,
        help="Halve the learning rate after this many plateau epochs; 0 disables it.",
    )
    parser.add_argument(
        "--model",
        choices=(
            "simple-cnn",
            "mobilenet-v3-small",
            "efficientnet-b0",
            "forensic-efficientnet-b0",
        ),
        default="simple-cnn",
    )
    parser.add_argument(
        "--fine-tune-backbone",
        action="store_true",
        help="Allow pretrained backbone weights to update during training.",
    )
    parser.add_argument(
        "--unfreeze-last-blocks",
        type=int,
        default=0,
        help="Train only the final N MobileNet feature blocks.",
    )
    parser.add_argument("--threshold", type=float, default=0.5)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument(
        "--balancing-strategy",
        choices=(
            "weighted-loss",
            "balanced-sampler",
            "balanced-epoch",
            "source-balanced-epoch",
            "none",
        ),
        default="weighted-loss",
    )
    parser.add_argument(
        "--balanced-samples-per-class",
        type=int,
        help="Cap each class in a balanced epoch and rotate subsets between epochs.",
    )
    parser.add_argument(
        "--source-temperature",
        type=float,
        default=0.5,
        help=(
            "Source-size exponent for source-balanced epochs: 0 gives equal "
            "sources, 1 follows raw source size, and 0.5 uses square roots."
        ),
    )
    parser.add_argument("--checkpoint-dir", type=Path, default=DEFAULT_CHECKPOINT_DIR)
    parser.add_argument("--resume", type=Path)
    parser.add_argument(
        "--initialize-from",
        type=Path,
        help="Load model weights only, then begin a fresh experiment.",
    )
    parser.add_argument(
        "--initialize-matching-from",
        type=Path,
        help=(
            "Load only checkpoint tensors whose names and shapes match the new "
            "model, allowing a new forensic head to reuse an RGB backbone."
        ),
    )
    parser.add_argument("--max-train-batches", type=int)
    parser.add_argument("--max-validation-batches", type=int)
    args = parser.parse_args()

    for name in ("epochs", "batch_size", "image_size"):
        if getattr(args, name) <= 0:
            parser.error(f"--{name.replace('_', '-')} must be positive")
    if args.learning_rate <= 0:
        parser.error("--learning-rate must be positive")
    if args.focal_gamma < 0:
        parser.error("--focal-gamma cannot be negative")
    if args.head_learning_rate is not None and args.head_learning_rate <= 0:
        parser.error("--head-learning-rate must be positive")
    if args.early_stopping_patience < 0 or args.lr_reduction_patience < 0:
        parser.error("patience values cannot be negative")
    if not 0.0 < args.threshold < 1.0:
        parser.error("--threshold must be between 0 and 1")
    if args.unfreeze_last_blocks < 0:
        parser.error("--unfreeze-last-blocks cannot be negative")
    if args.balanced_samples_per_class is not None and args.balanced_samples_per_class <= 0:
        parser.error("--balanced-samples-per-class must be positive")
    if (
        args.balanced_samples_per_class is not None
        and args.balancing_strategy
        not in {"balanced-epoch", "source-balanced-epoch"}
    ):
        parser.error(
            "--balanced-samples-per-class requires a balanced epoch strategy"
        )
    if not 0.0 <= args.source_temperature <= 1.0:
        parser.error("--source-temperature must be between 0 and 1")
    initialization_options = sum(
        option is not None
        for option in (args.resume, args.initialize_from, args.initialize_matching_from)
    )
    if initialization_options > 1:
        parser.error("resume and initialization options are mutually exclusive")
    if (
        args.balancing_strategy == "source-balanced-epoch"
        and args.balanced_samples_per_class is None
    ):
        parser.error("source-balanced epochs require --balanced-samples-per-class")
    if args.fine_tune_backbone and args.unfreeze_last_blocks:
        parser.error(
            "Use either --fine-tune-backbone or --unfreeze-last-blocks, not both"
        )
    if args.model == "simple-cnn" and (
        args.fine_tune_backbone or args.unfreeze_last_blocks
    ):
        parser.error("Backbone options apply only to pretrained models")
    if (
        args.head_learning_rate is not None
        and args.model != "forensic-efficientnet-b0"
    ):
        parser.error(
            "--head-learning-rate currently applies only to forensic-efficientnet-b0"
        )
    return args


def set_reproducible_seed(seed: int) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


def main() -> None:
    args = parse_args()
    set_reproducible_seed(args.seed)
    torch.hub.set_dir(str(PROJECT_ROOT / ".torch-cache"))

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    train_dataset = IMD2020Dataset(
        csv_path=args.split_root / "train.csv",
        project_root=PROJECT_ROOT,
        image_size=(args.image_size, args.image_size),
        augment=args.augment,
        forensic_augment=args.forensic_augment,
    )
    counts = class_counts(train_dataset)

    if args.balancing_strategy in {
        "balanced-sampler",
        "balanced-epoch",
        "source-balanced-epoch",
    }:
        if args.balancing_strategy == "balanced-epoch":
            sampler = balanced_epoch_sampler(
                train_dataset,
                seed=args.seed,
                samples_per_class=args.balanced_samples_per_class,
            )
        elif args.balancing_strategy == "source-balanced-epoch":
            sampler = source_balanced_epoch_sampler(
                train_dataset,
                seed=args.seed,
                samples_per_class=args.balanced_samples_per_class,
                source_temperature=args.source_temperature,
            )
        else:
            sampler = balanced_sampler(train_dataset, seed=args.seed)
        train_loader = DataLoader(
            train_dataset,
            batch_size=args.batch_size,
            sampler=sampler,
            num_workers=0,
        )
        loss_class_weights = None
    else:
        train_loader = DataLoader(
            train_dataset,
            batch_size=args.batch_size,
            shuffle=True,
            num_workers=0,
        )
        loss_class_weights = (
            balanced_class_weights(train_dataset).to(device)
            if args.balancing_strategy == "weighted-loss"
            else None
        )

    validation_loader = create_dataloader(
        args.split_root / "validation.csv",
        PROJECT_ROOT,
        image_size=(args.image_size, args.image_size),
        batch_size=args.batch_size,
        shuffle=False,
        num_workers=0,
    )

    should_download_pretrained = (
        args.resume is None
        and args.initialize_from is None
        and args.initialize_matching_from is None
    )
    if args.model == "mobilenet-v3-small":
        model = MobileNetTamperClassifier(
            pretrained=should_download_pretrained,
            freeze_backbone=not args.fine_tune_backbone,
            unfreeze_last_blocks=args.unfreeze_last_blocks,
        ).to(device)
    elif args.model == "efficientnet-b0":
        model = EfficientNetTamperClassifier(
            pretrained=should_download_pretrained,
            freeze_backbone=not args.fine_tune_backbone,
            unfreeze_last_blocks=args.unfreeze_last_blocks,
        ).to(device)
    elif args.model == "forensic-efficientnet-b0":
        model = ForensicEfficientNetTamperClassifier(
            pretrained=should_download_pretrained,
            freeze_backbone=not args.fine_tune_backbone,
            unfreeze_last_blocks=args.unfreeze_last_blocks,
        ).to(device)
    else:
        model = SimpleTamperClassifier().to(device)

    if args.initialize_from:
        initialization_checkpoint = torch.load(
            args.initialize_from,
            map_location=device,
            weights_only=False,
        )
        initialization_model = initialization_checkpoint.get("model_name")
        if initialization_model != type(model).__name__:
            raise ValueError(
                "Initialization checkpoint model does not match this run: "
                f"{initialization_model} != {type(model).__name__}"
            )
        model.load_state_dict(initialization_checkpoint["model_state_dict"])
        print(
            "Initialized model weights from epoch "
            f"{initialization_checkpoint['epoch']}: {args.initialize_from}"
        )
    elif args.initialize_matching_from:
        initialization_checkpoint = torch.load(
            args.initialize_matching_from,
            map_location=device,
            weights_only=False,
        )
        source_state = initialization_checkpoint["model_state_dict"]
        target_state = model.state_dict()
        matching_state = {
            key: value
            for key, value in source_state.items()
            if key in target_state and target_state[key].shape == value.shape
        }
        if not matching_state:
            raise ValueError("No compatible tensors were found in the source checkpoint")
        incompatible = model.load_state_dict(matching_state, strict=False)
        matched_parameters = sum(value.numel() for value in matching_state.values())
        print(
            f"Initialized {len(matching_state)} matching tensors "
            f"({matched_parameters:,} values) from epoch "
            f"{initialization_checkpoint['epoch']}: {args.initialize_matching_from}"
        )
        print(
            "New or shape-changed tensors left initialized: "
            f"{len(incompatible.missing_keys)}"
        )

    trainable_parameters = [
        parameter for parameter in model.parameters() if parameter.requires_grad
    ]
    if (
        isinstance(model, ForensicEfficientNetTamperClassifier)
        and args.head_learning_rate is not None
    ):
        head_parameters = [
            parameter
            for module in (model.forensic_features, model.network.classifier)
            for parameter in module.parameters()
            if parameter.requires_grad
        ]
        head_parameter_ids = {id(parameter) for parameter in head_parameters}
        backbone_parameters = [
            parameter
            for parameter in trainable_parameters
            if id(parameter) not in head_parameter_ids
        ]
        optimizer = torch.optim.Adam(
            [
                {"params": backbone_parameters, "lr": args.learning_rate},
                {"params": head_parameters, "lr": args.head_learning_rate},
            ]
        )
    else:
        optimizer = torch.optim.Adam(trainable_parameters, lr=args.learning_rate)
    scheduler = (
        torch.optim.lr_scheduler.ReduceLROnPlateau(
            optimizer,
            mode="max",
            factor=0.5,
            patience=args.lr_reduction_patience,
        )
        if args.lr_reduction_patience
        else None
    )
    start_epoch = 1
    best_validation_macro_f1 = -1.0
    epochs_without_improvement = 0
    history: list[dict[str, object]] = []

    if args.resume:
        checkpoint = torch.load(
            args.resume,
            map_location=device,
            weights_only=False,
        )
        checkpoint_strategy = checkpoint.get("configuration", {}).get(
            "balancing_strategy",
            "weighted-loss",
        )
        if checkpoint_strategy != args.balancing_strategy:
            raise ValueError(
                "Checkpoint balancing strategy does not match this run: "
                f"{checkpoint_strategy} != {args.balancing_strategy}"
            )
        checkpoint_model = checkpoint.get("model_name")
        if checkpoint_model != type(model).__name__:
            raise ValueError(
                "Checkpoint model does not match this run: "
                f"{checkpoint_model} != {type(model).__name__}"
            )
        checkpoint_fine_tuning = checkpoint.get("configuration", {}).get(
            "fine_tune_backbone",
            False,
        )
        if checkpoint_fine_tuning != args.fine_tune_backbone:
            raise ValueError(
                "Checkpoint fine-tuning mode does not match this run"
            )
        checkpoint_unfrozen_blocks = checkpoint.get("configuration", {}).get(
            "unfreeze_last_blocks",
            0,
        )
        if checkpoint_unfrozen_blocks != args.unfreeze_last_blocks:
            raise ValueError(
                "Checkpoint partial fine-tuning mode does not match this run"
            )
        model.load_state_dict(checkpoint["model_state_dict"])
        optimizer.load_state_dict(checkpoint["optimizer_state_dict"])
        if scheduler is not None and checkpoint.get("scheduler_state_dict"):
            scheduler.load_state_dict(checkpoint["scheduler_state_dict"])
        start_epoch = int(checkpoint["epoch"]) + 1
        best_validation_macro_f1 = float(
            checkpoint.get(
                "best_validation_macro_f1",
                checkpoint.get("best_validation_f1", -1.0),
            )
        )
        history = list(checkpoint.get("history", []))
        epochs_without_improvement = int(
            checkpoint.get("epochs_without_improvement", 0)
        )
        print(f"Resuming after epoch {start_epoch - 1}: {args.resume}")

    limited_run = (
        args.max_train_batches is not None
        or args.max_validation_batches is not None
    )
    filename_prefix = "smoke_" if limited_run else ""
    best_path = args.checkpoint_dir / f"{filename_prefix}best_classifier.pt"
    last_path = args.checkpoint_dir / f"{filename_prefix}last_classifier.pt"
    history_path = args.checkpoint_dir / f"{filename_prefix}training_history.json"

    configuration = {
        "epochs": args.epochs,
        "batch_size": args.batch_size,
        "image_size": args.image_size,
        "split_root": str(args.split_root.resolve()),
        "augment": args.augment,
        "forensic_augment": args.forensic_augment,
        "focal_gamma": args.focal_gamma,
        "learning_rate": args.learning_rate,
        "head_learning_rate": args.head_learning_rate,
        "early_stopping_patience": args.early_stopping_patience,
        "lr_reduction_patience": args.lr_reduction_patience,
        "model": args.model,
        "fine_tune_backbone": args.fine_tune_backbone,
        "unfreeze_last_blocks": args.unfreeze_last_blocks,
        "initialized_from": str(args.initialize_from) if args.initialize_from else None,
        "initialized_matching_from": (
            str(args.initialize_matching_from)
            if args.initialize_matching_from
            else None
        ),
        "threshold": args.threshold,
        "seed": args.seed,
        "balancing_strategy": args.balancing_strategy,
        "balanced_samples_per_class": args.balanced_samples_per_class,
        "source_temperature": args.source_temperature,
        "device": str(device),
        "limited_run": limited_run,
        "max_train_batches": args.max_train_batches,
        "max_validation_batches": args.max_validation_batches,
    }

    print(f"Device: {device}")
    print(f"Model: {type(model).__name__}")
    print(f"Trainable parameters: {sum(p.numel() for p in trainable_parameters):,}")
    print(f"Class counts: authentic={counts[0]}, manipulated={counts[1]}")
    print(f"Balancing strategy: {args.balancing_strategy}")
    if args.head_learning_rate is not None:
        print(
            "Learning rates: "
            f"backbone={args.learning_rate:.2e}, "
            f"forensic/head={args.head_learning_rate:.2e}"
        )
    if loss_class_weights is None:
        loss_name = "BCEWithLogitsLoss"
        if args.focal_gamma > 0:
            loss_name += f" with focal gamma {args.focal_gamma:g}"
        print(f"Loss: {loss_name}")
    else:
        print(
            "Loss weights: "
            f"authentic={loss_class_weights[0].item():.4f}, "
            f"manipulated={loss_class_weights[1].item():.4f}"
        )
    if limited_run:
        print("SMOKE TEST: only limited batches will be processed.")

    for epoch in range(start_epoch, args.epochs + 1):
        training_metrics = train_one_epoch(
            model,
            train_loader,
            optimizer,
            device,
            loss_class_weights,
            focal_gamma=args.focal_gamma,
            max_batches=args.max_train_batches,
        )
        validation_metrics = validate_classifier(
            model,
            validation_loader,
            device,
            threshold=args.threshold,
            max_batches=args.max_validation_batches,
        )

        epoch_result: dict[str, object] = {
            "epoch": epoch,
            "training": training_metrics,
            "validation": validation_metrics,
        }
        history.append(epoch_result)

        validation_macro_f1 = float(validation_metrics["macro_f1"])
        improved = validation_macro_f1 > best_validation_macro_f1
        if improved:
            best_validation_macro_f1 = validation_macro_f1
            epochs_without_improvement = 0
        else:
            epochs_without_improvement += 1
        if scheduler is not None:
            scheduler.step(validation_macro_f1)
        current_learning_rate = float(optimizer.param_groups[0]["lr"])
        epoch_result["learning_rate"] = current_learning_rate
        epoch_result["learning_rates"] = [
            float(group["lr"]) for group in optimizer.param_groups
        ]

        checkpoint_state = {
            "epoch": epoch,
            "model_name": type(model).__name__,
            "model_state_dict": model.state_dict(),
            "optimizer_state_dict": optimizer.state_dict(),
            "scheduler_state_dict": scheduler.state_dict() if scheduler else None,
            "best_validation_macro_f1": best_validation_macro_f1,
            "epochs_without_improvement": epochs_without_improvement,
            "class_counts": counts,
            "class_weights": (
                loss_class_weights.detach().cpu()
                if loss_class_weights is not None
                else None
            ),
            "configuration": configuration,
            "validation_metrics": validation_metrics,
            "history": history,
            "torch_version": str(torch.__version__),
        }
        save_checkpoint(last_path, checkpoint_state)
        if improved:
            save_checkpoint(best_path, checkpoint_state)

        history_path.parent.mkdir(parents=True, exist_ok=True)
        history_path.write_text(json.dumps(history, indent=2), encoding="utf-8")

        print(
            f"Epoch {epoch}/{args.epochs} | "
            f"train loss {float(training_metrics['loss']):.4f} | "
            f"validation loss {float(validation_metrics['loss']):.4f} | "
            f"accuracy {float(validation_metrics['accuracy']):.4f} | "
            f"balanced accuracy {float(validation_metrics['balanced_accuracy']):.4f} | "
            f"macro-F1 {validation_macro_f1:.4f} | "
            f"lr {current_learning_rate:.2e} | "
            f"best saved {'yes' if improved else 'no'}"
        )
        if (
            args.early_stopping_patience
            and epochs_without_improvement >= args.early_stopping_patience
        ):
            print(
                "Early stopping: validation macro-F1 did not improve for "
                f"{epochs_without_improvement} epochs."
            )
            break

    print(f"Last checkpoint: {last_path}")
    print(f"Best checkpoint: {best_path}")
    print(f"History: {history_path}")
    if limited_run:
        print("Smoke checkpoints are test artifacts, not trained production models.")


if __name__ == "__main__":
    main()
