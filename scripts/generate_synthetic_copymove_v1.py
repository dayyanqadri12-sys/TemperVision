"""Generate deterministic copy-move forgeries from split-safe authentic images."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageOps


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SOURCE_SPLIT_ROOT = PROJECT_ROOT / "dataset" / "splits" / "imd2020_cycle2_diverse"
DEFAULT_OUTPUT_ROOT = PROJECT_ROOT / "dataset" / "generated" / "copy_move_v1"
DEFAULT_SPLIT_ROOT = PROJECT_ROOT / "dataset" / "splits" / "synthetic_copymove_v1"
FIELDS = [
    "split",
    "group_id",
    "sample_id",
    "image_path",
    "mask_path",
    "original_path",
    "label",
    "label_name",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-root", type=Path, default=DEFAULT_OUTPUT_ROOT)
    parser.add_argument("--split-root", type=Path, default=DEFAULT_SPLIT_ROOT)
    parser.add_argument("--train-count", type=int, default=800)
    parser.add_argument("--validation-count", type=int, default=100)
    parser.add_argument("--canvas-size", type=int, default=512)
    parser.add_argument("--seed", type=int, default=20261205)
    args = parser.parse_args()
    if min(args.train_count, args.validation_count, args.canvas_size) <= 0:
        parser.error("counts and canvas size must be positive")
    return args


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file_handle:
        for chunk in iter(lambda: file_handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def project_path(path: Path) -> str:
    return path.resolve().relative_to(PROJECT_ROOT).as_posix()


def authentic_rows(csv_path: Path) -> list[dict[str, str]]:
    with csv_path.open(newline="", encoding="utf-8") as csv_file:
        rows = [row for row in csv.DictReader(csv_file) if int(row["label"]) == 0]
    if not rows:
        raise ValueError(f"No authentic rows found in {csv_path}")
    return rows


def non_overlapping_destination(
    rng: random.Random,
    canvas_size: int,
    source_box: tuple[int, int, int, int],
    patch_size: tuple[int, int],
) -> tuple[int, int]:
    patch_width, patch_height = patch_size
    best_position: tuple[int, int] | None = None
    best_overlap_ratio = 1.0
    for _ in range(100):
        left = rng.randint(0, canvas_size - patch_width)
        top = rng.randint(0, canvas_size - patch_height)
        destination_box = (left, top, left + patch_width, top + patch_height)
        intersection_width = max(
            0,
            min(source_box[2], destination_box[2])
            - max(source_box[0], destination_box[0]),
        )
        intersection_height = max(
            0,
            min(source_box[3], destination_box[3])
            - max(source_box[1], destination_box[1]),
        )
        overlap_ratio = (
            intersection_width * intersection_height / (patch_width * patch_height)
        )
        if overlap_ratio < best_overlap_ratio:
            best_overlap_ratio = overlap_ratio
            best_position = (left, top)
        if overlap_ratio <= 0.05:
            return left, top
    if best_position is not None and best_overlap_ratio <= 0.25:
        return best_position
    raise RuntimeError("Could not place a non-overlapping copy-move patch")


def create_forgery(
    source_path: Path,
    image_path: Path,
    mask_path: Path,
    canvas_size: int,
    seed: int,
) -> float:
    rng = random.Random(seed)
    with Image.open(source_path) as source_file:
        canvas = ImageOps.fit(
            source_file.convert("RGB"),
            (canvas_size, canvas_size),
            method=Image.Resampling.LANCZOS,
        )
    minimum_patch = max(48, canvas_size // 10)
    maximum_patch = max(minimum_patch + 1, canvas_size // 3)
    width = rng.randint(minimum_patch, maximum_patch)
    height = rng.randint(minimum_patch, maximum_patch)
    source_left = rng.randint(0, canvas_size - width)
    source_top = rng.randint(0, canvas_size - height)
    source_box = (
        source_left,
        source_top,
        source_left + width,
        source_top + height,
    )
    patch = canvas.crop(source_box)
    shape = Image.new("L", (width, height), 0)
    draw = ImageDraw.Draw(shape)
    if rng.random() < 0.5:
        draw.ellipse((0, 0, width - 1, height - 1), fill=255)
    else:
        radius = max(8, min(width, height) // rng.randint(4, 8))
        draw.rounded_rectangle((0, 0, width - 1, height - 1), radius=radius, fill=255)
    scale = rng.uniform(0.82, 1.18)
    scaled_size = (
        max(24, int(round(width * scale))),
        max(24, int(round(height * scale))),
    )
    patch = patch.resize(scaled_size, Image.Resampling.BICUBIC)
    shape = shape.resize(scaled_size, Image.Resampling.BICUBIC)
    angle = rng.choice((-15, -10, -5, 0, 0, 5, 10, 15))
    patch = patch.rotate(angle, Image.Resampling.BICUBIC, expand=True)
    shape = shape.rotate(angle, Image.Resampling.BICUBIC, expand=True)
    if patch.width >= canvas_size or patch.height >= canvas_size:
        raise ValueError("Generated patch is too large for the canvas")
    destination = non_overlapping_destination(
        rng,
        canvas_size,
        source_box,
        patch.size,
    )
    blend_mask = shape.filter(ImageFilter.GaussianBlur(radius=rng.uniform(0.8, 2.0)))
    canvas.paste(patch, destination, blend_mask)
    binary_patch = shape.point(lambda value: 255 if value >= 128 else 0)
    ground_truth = Image.new("L", (canvas_size, canvas_size), 0)
    ground_truth.paste(binary_patch, destination)
    image_path.parent.mkdir(parents=True, exist_ok=True)
    mask_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(image_path, format="PNG", optimize=True)
    ground_truth.save(mask_path, format="PNG", optimize=True)
    mask_array = np.asarray(ground_truth, dtype=np.uint8)
    foreground = int((mask_array >= 128).sum())
    if foreground == 0:
        raise ValueError("Synthetic copy-move mask is empty")
    return float(foreground / mask_array.size * 100.0)


def main() -> None:
    args = parse_args()
    output_root = args.output_root.resolve()
    split_root = args.split_root.resolve()
    for destination in (output_root, split_root):
        try:
            destination.relative_to(PROJECT_ROOT)
        except ValueError as error:
            raise ValueError("Output paths must stay inside TamperVision") from error
    requested = {"train": args.train_count, "validation": args.validation_count}
    generated: dict[str, list[dict[str, str]]] = {"train": [], "validation": []}
    edited_percentages: list[float] = []
    for split in ("train", "validation"):
        rows = authentic_rows(SOURCE_SPLIT_ROOT / f"{split}.csv")
        if len(rows) < requested[split]:
            raise ValueError(f"Not enough authentic {split} rows")
        rng = random.Random(args.seed + (0 if split == "train" else 1))
        selected = rng.sample(rows, requested[split])
        for index, source in enumerate(selected, start=1):
            sample_name = f"{split}-{index:04d}"
            image_path = output_root / "images" / split / f"{sample_name}.png"
            mask_path = output_root / "masks" / split / f"{sample_name}.png"
            source_path = (PROJECT_ROOT / source["image_path"]).resolve()
            percentage = create_forgery(
                source_path,
                image_path,
                mask_path,
                args.canvas_size,
                args.seed * 100000 + index + (0 if split == "train" else 50000),
            )
            edited_percentages.append(percentage)
            generated[split].append(
                {
                    "split": split,
                    "group_id": f"synthetic-copymove:{source['group_id']}",
                    "sample_id": f"synthetic-copymove-{sample_name}",
                    "image_path": project_path(image_path),
                    "mask_path": project_path(mask_path),
                    "original_path": source["image_path"],
                    "label": "1",
                    "label_name": "manipulated",
                }
            )
    train_sources = {row["original_path"] for row in generated["train"]}
    validation_sources = {row["original_path"] for row in generated["validation"]}
    if train_sources & validation_sources:
        raise ValueError("Synthetic train/validation source overlap detected")
    split_root.mkdir(parents=True, exist_ok=True)
    for split, rows in generated.items():
        csv_path = split_root / f"{split}.csv"
        with csv_path.open("w", newline="", encoding="utf-8") as csv_file:
            writer = csv.DictWriter(csv_file, fieldnames=FIELDS)
            writer.writeheader()
            writer.writerows(rows)
    audit = {
        "status": "passed",
        "dataset": "synthetic_copy_move_v1",
        "purpose": "training and validation only; deterministic target-mask generation",
        "source_split_root": str(SOURCE_SPLIT_ROOT),
        "seed": args.seed,
        "canvas_size": args.canvas_size,
        "train_rows": len(generated["train"]),
        "validation_rows": len(generated["validation"]),
        "source_overlap": 0,
        "mean_edited_percent": float(np.mean(edited_percentages)),
        "minimum_edited_percent": float(np.min(edited_percentages)),
        "maximum_edited_percent": float(np.max(edited_percentages)),
        "train_csv_sha256": sha256_file(split_root / "train.csv"),
        "validation_csv_sha256": sha256_file(split_root / "validation.csv"),
    }
    audit_path = output_root / "audit.json"
    audit_path.write_text(json.dumps(audit, indent=2), encoding="utf-8")
    print(json.dumps(audit, indent=2))


if __name__ == "__main__":
    main()
