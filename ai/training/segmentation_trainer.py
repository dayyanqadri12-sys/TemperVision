"""Training and validation utilities for tamper-mask segmentation."""

from __future__ import annotations

import torch
from torch import nn
from torch.nn import functional as F
from torch.utils.data import DataLoader


def bce_dice_loss(
    logits: torch.Tensor,
    masks: torch.Tensor,
    *,
    positive_pixel_weight: float = 8.0,
) -> torch.Tensor:
    """Combine stable pixel BCE with overlap-focused soft Dice loss."""

    positive_weight = torch.tensor(
        [positive_pixel_weight],
        dtype=logits.dtype,
        device=logits.device,
    )
    bce = F.binary_cross_entropy_with_logits(
        logits,
        masks,
        pos_weight=positive_weight,
    )
    probabilities = torch.sigmoid(logits)
    dimensions = (1, 2, 3)
    intersection = (probabilities * masks).sum(dim=dimensions)
    denominator = probabilities.sum(dim=dimensions) + masks.sum(dim=dimensions)
    dice = (2.0 * intersection + 1.0) / (denominator + 1.0)
    return 0.5 * bce + 0.5 * (1.0 - dice.mean())


def train_segmenter_epoch(
    model: nn.Module,
    loader: DataLoader,
    optimizer: torch.optim.Optimizer,
    device: torch.device,
    positive_pixel_weight: float,
    *,
    max_batches: int | None = None,
) -> dict[str, float | int]:
    model.train()
    loss_sum = 0.0
    samples = 0
    batches = 0
    for batch_index, batch in enumerate(loader):
        if max_batches is not None and batch_index >= max_batches:
            break
        images = batch["image"].to(device)
        masks = batch["mask"].to(device)
        optimizer.zero_grad(set_to_none=True)
        logits = model(images)
        loss = bce_dice_loss(
            logits,
            masks,
            positive_pixel_weight=positive_pixel_weight,
        )
        loss.backward()
        optimizer.step()
        batch_size = images.shape[0]
        loss_sum += loss.item() * batch_size
        samples += batch_size
        batches += 1
    if not samples:
        raise RuntimeError("The segmentation training loader produced no samples")
    return {"loss": loss_sum / samples, "samples": samples, "batches": batches}


def validate_segmenter(
    model: nn.Module,
    loader: DataLoader,
    device: torch.device,
    positive_pixel_weight: float,
    *,
    threshold: float = 0.5,
    max_batches: int | None = None,
) -> dict[str, float | int]:
    model.eval()
    loss_sum = 0.0
    samples = 0
    batches = 0
    manipulated_dice_sum = 0.0
    manipulated_iou_sum = 0.0
    manipulated_count = 0
    authentic_false_positive_sum = 0.0
    authentic_count = 0
    edited_percent_error_sum = 0.0
    pixel_true_positive = 0
    pixel_false_positive = 0
    pixel_false_negative = 0

    with torch.no_grad():
        for batch_index, batch in enumerate(loader):
            if max_batches is not None and batch_index >= max_batches:
                break
            images = batch["image"].to(device)
            masks = batch["mask"].to(device)
            labels = batch["label"].to(device)
            logits = model(images)
            loss = bce_dice_loss(
                logits,
                masks,
                positive_pixel_weight=positive_pixel_weight,
            )
            predictions = torch.sigmoid(logits) >= threshold
            targets = masks >= 0.5
            batch_size = images.shape[0]
            loss_sum += loss.item() * batch_size
            samples += batch_size
            batches += 1

            for index in range(batch_size):
                prediction = predictions[index]
                target = targets[index]
                if int(labels[index].item()) == 1:
                    intersection = int((prediction & target).sum().item())
                    prediction_pixels = int(prediction.sum().item())
                    target_pixels = int(target.sum().item())
                    union = prediction_pixels + target_pixels - intersection
                    manipulated_dice_sum += (
                        (2.0 * intersection) / (prediction_pixels + target_pixels)
                        if prediction_pixels + target_pixels
                        else 1.0
                    )
                    manipulated_iou_sum += intersection / union if union else 1.0
                    edited_percent_error_sum += abs(
                        prediction.float().mean().item()
                        - target.float().mean().item()
                    ) * 100.0
                    manipulated_count += 1
                    pixel_true_positive += intersection
                    pixel_false_positive += int((prediction & ~target).sum().item())
                    pixel_false_negative += int((~prediction & target).sum().item())
                else:
                    authentic_false_positive_sum += prediction.float().mean().item()
                    authentic_count += 1

    if not samples:
        raise RuntimeError("The segmentation validation loader produced no samples")
    precision_denominator = pixel_true_positive + pixel_false_positive
    recall_denominator = pixel_true_positive + pixel_false_negative
    mean_dice = manipulated_dice_sum / manipulated_count if manipulated_count else 0.0
    authentic_false_positive_rate = (
        authentic_false_positive_sum / authentic_count if authentic_count else 0.0
    )
    authentic_clean_score = 1.0 - authentic_false_positive_rate
    return {
        "loss": loss_sum / samples,
        "manipulated_dice": mean_dice,
        "manipulated_iou": (
            manipulated_iou_sum / manipulated_count if manipulated_count else 0.0
        ),
        "pixel_precision": (
            pixel_true_positive / precision_denominator if precision_denominator else 0.0
        ),
        "pixel_recall": (
            pixel_true_positive / recall_denominator if recall_denominator else 0.0
        ),
        "authentic_false_positive_rate": authentic_false_positive_rate,
        "authentic_clean_score": authentic_clean_score,
        "edited_percent_mae": (
            edited_percent_error_sum / manipulated_count if manipulated_count else 0.0
        ),
        "localization_score": 0.8 * mean_dice + 0.2 * authentic_clean_score,
        "manipulated_samples": manipulated_count,
        "authentic_samples": authentic_count,
        "samples": samples,
        "batches": batches,
    }
