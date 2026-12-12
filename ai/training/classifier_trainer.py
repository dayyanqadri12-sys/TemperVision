"""Reusable training, validation, balancing, and checkpoint functions."""

from __future__ import annotations

from collections import Counter
import math
from pathlib import Path
from typing import Any

import torch
from torch import nn
from torch.nn import functional as F
from torch.utils.data import DataLoader, Sampler, WeightedRandomSampler

from ai.data import IMD2020Dataset


def class_counts(dataset: IMD2020Dataset) -> dict[int, int]:
    """Count authentic (0) and manipulated (1) rows in a prepared split."""

    counts = Counter(int(row["label"]) for row in dataset.rows)
    if counts[0] == 0 or counts[1] == 0:
        raise ValueError("Training requires both authentic and manipulated samples")
    return {0: counts[0], 1: counts[1]}


def balanced_class_weights(dataset: IMD2020Dataset) -> torch.Tensor:
    """Give each class equal total importance in the training loss."""

    counts = class_counts(dataset)
    total = counts[0] + counts[1]
    return torch.tensor(
        [
            total / (2.0 * counts[0]),
            total / (2.0 * counts[1]),
        ],
        dtype=torch.float32,
    )


def balanced_sampler(
    dataset: IMD2020Dataset,
    *,
    seed: int,
) -> WeightedRandomSampler:
    """Sample both classes with approximately equal frequency each epoch."""

    counts = class_counts(dataset)
    sample_weights = torch.tensor(
        [1.0 / counts[int(row["label"])] for row in dataset.rows],
        dtype=torch.double,
    )
    generator = torch.Generator().manual_seed(seed)
    return WeightedRandomSampler(
        weights=sample_weights,
        num_samples=len(dataset),
        replacement=True,
        generator=generator,
    )


class BalancedEpochSampler(Sampler[int]):
    """Use every minority-class row once and a new majority subset each epoch."""

    def __init__(
        self,
        dataset: IMD2020Dataset,
        *,
        seed: int,
        samples_per_class: int | None = None,
    ) -> None:
        counts = class_counts(dataset)
        if samples_per_class is not None and samples_per_class <= 0:
            raise ValueError("samples_per_class must be positive")
        self.indices = {
            label: [
                index
                for index, row in enumerate(dataset.rows)
                if int(row["label"]) == label
            ]
            for label in (0, 1)
        }
        self.per_class = min(counts.values())
        if samples_per_class is not None:
            self.per_class = min(self.per_class, samples_per_class)
        self.generator = torch.Generator().manual_seed(seed)

    def __iter__(self):  # type: ignore[override]
        selected: list[torch.Tensor] = []
        for label in (0, 1):
            indices = torch.tensor(self.indices[label], dtype=torch.long)
            order = torch.randperm(len(indices), generator=self.generator)
            selected.append(indices[order[: self.per_class]])
        combined = torch.cat(selected)
        combined_order = torch.randperm(len(combined), generator=self.generator)
        return iter(combined[combined_order].tolist())

    def __len__(self) -> int:
        return self.per_class * 2


def balanced_epoch_sampler(
    dataset: IMD2020Dataset,
    *,
    seed: int,
    samples_per_class: int | None = None,
) -> BalancedEpochSampler:
    """Create a no-replacement, class-balanced sampler for each epoch."""

    return BalancedEpochSampler(
        dataset,
        seed=seed,
        samples_per_class=samples_per_class,
    )


def dataset_source(row: dict[str, str]) -> str:
    """Return the dataset source recorded by a combined split row."""

    explicit_source = row.get("dataset", "").strip()
    if explicit_source:
        return explicit_source
    group_id = row.get("group_id", "")
    return group_id.split(":", 1)[0] if ":" in group_id else "unknown"


class SourceBalancedEpochSampler(Sampler[int]):
    """Balance labels while reducing domination by the largest data source.

    Within each class, source allocations are proportional to the square root
    of available rows. This boosts smaller forensic datasets without giving a
    tiny source the same weight as a source with tens of thousands of images.
    """

    def __init__(
        self,
        dataset: IMD2020Dataset,
        *,
        seed: int,
        samples_per_class: int,
        source_temperature: float = 0.5,
    ) -> None:
        if samples_per_class <= 0:
            raise ValueError("samples_per_class must be positive")
        if not 0.0 <= source_temperature <= 1.0:
            raise ValueError("source_temperature must be between 0 and 1")
        self.samples_per_class = samples_per_class
        self.source_temperature = source_temperature
        self.generator = torch.Generator().manual_seed(seed)
        self.indices: dict[int, dict[str, list[int]]] = {0: {}, 1: {}}
        for index, row in enumerate(dataset.rows):
            label = int(row["label"])
            source = dataset_source(row)
            self.indices[label].setdefault(source, []).append(index)
        if not self.indices[0] or not self.indices[1]:
            raise ValueError("Source-balanced training requires both classes")

    def allocations(self, label: int) -> dict[str, int]:
        sources = self.indices[label]
        weights = {
            source: len(indices) ** self.source_temperature
            for source, indices in sources.items()
        }
        weight_sum = sum(weights.values())
        raw = {
            source: self.samples_per_class * weight / weight_sum
            for source, weight in weights.items()
        }
        allocation = {source: math.floor(value) for source, value in raw.items()}
        remainder = self.samples_per_class - sum(allocation.values())
        fractional_order = sorted(
            sources,
            key=lambda source: (raw[source] - allocation[source], source),
            reverse=True,
        )
        for source in fractional_order[:remainder]:
            allocation[source] += 1
        return allocation

    def sample_source(self, indices: list[int], count: int) -> torch.Tensor:
        available = torch.tensor(indices, dtype=torch.long)
        if count == 0:
            return torch.empty(0, dtype=torch.long)
        selections: list[torch.Tensor] = []
        remaining = count
        while remaining:
            order = torch.randperm(len(available), generator=self.generator)
            take = min(remaining, len(available))
            selections.append(available[order[:take]])
            remaining -= take
        return torch.cat(selections)

    def __iter__(self):  # type: ignore[override]
        selected: list[torch.Tensor] = []
        for label in (0, 1):
            for source, count in self.allocations(label).items():
                selected.append(self.sample_source(self.indices[label][source], count))
        combined = torch.cat(selected)
        order = torch.randperm(len(combined), generator=self.generator)
        return iter(combined[order].tolist())

    def __len__(self) -> int:
        return self.samples_per_class * 2


def source_balanced_epoch_sampler(
    dataset: IMD2020Dataset,
    *,
    seed: int,
    samples_per_class: int,
    source_temperature: float = 0.5,
) -> SourceBalancedEpochSampler:
    """Create a deterministic class- and source-aware rotating sampler."""

    return SourceBalancedEpochSampler(
        dataset,
        seed=seed,
        samples_per_class=samples_per_class,
        source_temperature=source_temperature,
    )


def train_one_epoch(
    model: nn.Module,
    loader: DataLoader,
    optimizer: torch.optim.Optimizer,
    device: torch.device,
    class_weights: torch.Tensor | None,
    *,
    focal_gamma: float = 0.0,
    max_batches: int | None = None,
) -> dict[str, float | int]:
    """Train with BCE, optional class weights, and optional focal weighting."""

    model.train()
    loss_sum = 0.0
    processed_samples = 0
    processed_batches = 0

    for batch_index, batch in enumerate(loader):
        if max_batches is not None and batch_index >= max_batches:
            break

        images = batch["image"].to(device)
        labels = batch["label"].to(device)

        optimizer.zero_grad(set_to_none=True)
        logits = model(images)
        per_sample_loss = F.binary_cross_entropy_with_logits(
            logits,
            labels.float(),
            reduction="none",
        )
        if focal_gamma > 0.0:
            probabilities = torch.sigmoid(logits)
            target_probabilities = torch.where(
                labels.bool(),
                probabilities,
                1.0 - probabilities,
            )
            per_sample_loss = (
                (1.0 - target_probabilities).pow(focal_gamma) * per_sample_loss
            )
        if class_weights is None:
            loss = per_sample_loss.mean()
        else:
            sample_weights = class_weights[labels.long()]
            loss = (per_sample_loss * sample_weights).mean()
        loss.backward()
        optimizer.step()

        batch_size = images.shape[0]
        loss_sum += loss.item() * batch_size
        processed_samples += batch_size
        processed_batches += 1

    if processed_samples == 0:
        raise RuntimeError("The training loader did not produce any samples")

    return {
        "loss": loss_sum / processed_samples,
        "samples": processed_samples,
        "batches": processed_batches,
    }


def validate_classifier(
    model: nn.Module,
    loader: DataLoader,
    device: torch.device,
    *,
    threshold: float = 0.5,
    max_batches: int | None = None,
) -> dict[str, float | int]:
    """Evaluate without gradients or model updates."""

    model.eval()
    loss_function = nn.BCEWithLogitsLoss()
    loss_sum = 0.0
    processed_samples = 0
    processed_batches = 0
    true_positive = 0
    true_negative = 0
    false_positive = 0
    false_negative = 0

    with torch.no_grad():
        for batch_index, batch in enumerate(loader):
            if max_batches is not None and batch_index >= max_batches:
                break

            images = batch["image"].to(device)
            labels = batch["label"].to(device)
            logits = model(images)
            loss = loss_function(logits, labels.float())
            predictions = (torch.sigmoid(logits) >= threshold).long()

            true_positive += int(((predictions == 1) & (labels == 1)).sum().item())
            true_negative += int(((predictions == 0) & (labels == 0)).sum().item())
            false_positive += int(((predictions == 1) & (labels == 0)).sum().item())
            false_negative += int(((predictions == 0) & (labels == 1)).sum().item())

            batch_size = images.shape[0]
            loss_sum += loss.item() * batch_size
            processed_samples += batch_size
            processed_batches += 1

    if processed_samples == 0:
        raise RuntimeError("The validation loader did not produce any samples")

    accuracy = (true_positive + true_negative) / processed_samples
    precision_denominator = true_positive + false_positive
    recall_denominator = true_positive + false_negative
    specificity_denominator = true_negative + false_positive
    precision = (
        true_positive / precision_denominator if precision_denominator else 0.0
    )
    recall = true_positive / recall_denominator if recall_denominator else 0.0
    specificity = (
        true_negative / specificity_denominator if specificity_denominator else 0.0
    )
    f1_denominator = precision + recall
    manipulated_f1 = (
        2.0 * precision * recall / f1_denominator if f1_denominator else 0.0
    )
    authentic_precision_denominator = true_negative + false_negative
    authentic_precision = (
        true_negative / authentic_precision_denominator
        if authentic_precision_denominator
        else 0.0
    )
    authentic_f1_denominator = authentic_precision + specificity
    authentic_f1 = (
        2.0 * authentic_precision * specificity / authentic_f1_denominator
        if authentic_f1_denominator
        else 0.0
    )
    macro_f1 = (authentic_f1 + manipulated_f1) / 2.0

    return {
        "loss": loss_sum / processed_samples,
        "accuracy": accuracy,
        "precision": precision,
        "recall": recall,
        "specificity": specificity,
        "balanced_accuracy": (recall + specificity) / 2.0,
        "f1_manipulated": manipulated_f1,
        "f1_authentic": authentic_f1,
        "macro_f1": macro_f1,
        "true_positive": true_positive,
        "true_negative": true_negative,
        "false_positive": false_positive,
        "false_negative": false_negative,
        "samples": processed_samples,
        "batches": processed_batches,
    }


def save_checkpoint(path: Path, state: dict[str, Any]) -> None:
    """Atomically write a checkpoint so an interruption cannot leave half a file."""

    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = path.with_suffix(f"{path.suffix}.tmp")
    torch.save(state, temporary_path)
    temporary_path.replace(path)
