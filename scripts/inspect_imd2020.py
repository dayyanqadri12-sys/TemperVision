"""Validate the extracted IMD2020 dataset and create a visual preview."""

from __future__ import annotations

import json
import statistics
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

from imd2020_dataset import ImageGroup, ManipulatedSample, discover_groups


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATASET_ROOT = PROJECT_ROOT / "dataset" / "raw" / "imd2020" / "extracted"
AUDIT_PATH = PROJECT_ROOT / "dataset" / "metadata" / "imd2020_audit.json"
PREVIEW_PATH = PROJECT_ROOT / "outputs" / "imd2020_dataset_preview.png"


def load_image(path: Path, mode: str) -> Image.Image:
    """Load the complete image into memory so truncated files are detected."""

    with Image.open(path) as image:
        image.load()
        return image.convert(mode)


def make_panel(image: Image.Image, label: str) -> Image.Image:
    """Place an image in a labelled panel without changing its aspect ratio."""

    panel_width = 460
    image_height = 300
    label_height = 42
    panel = Image.new("RGB", (panel_width, label_height + image_height), "white")
    thumbnail = ImageOps.contain(
        image.convert("RGB"),
        (panel_width, image_height),
        method=Image.Resampling.LANCZOS,
    )
    x = (panel_width - thumbnail.width) // 2
    y = label_height + (image_height - thumbnail.height) // 2
    panel.paste(thumbnail, (x, y))

    draw = ImageDraw.Draw(panel)
    try:
        font = ImageFont.load_default(size=20)
    except TypeError:
        font = ImageFont.load_default()
    text_box = draw.textbbox((0, 0), label, font=font)
    text_width = text_box[2] - text_box[0]
    draw.text(((panel_width - text_width) // 2, 10), label, fill="black", font=font)
    return panel


def create_preview(sample: ManipulatedSample, edited_percent: float) -> None:
    """Create original, manipulated, mask, and red-overlay comparison panels."""

    original = load_image(sample.original_path, "RGB")
    manipulated = load_image(sample.image_path, "RGB")
    mask = load_image(sample.mask_path, "L")

    if original.size != manipulated.size:
        original = original.resize(manipulated.size, Image.Resampling.LANCZOS)
    if mask.size != manipulated.size:
        mask = mask.resize(manipulated.size, Image.Resampling.NEAREST)

    binary_mask = mask.point(lambda value: 255 if value > 127 else 0)
    red_layer = Image.new("RGB", manipulated.size, (255, 35, 35))
    tinted = Image.blend(manipulated, red_layer, 0.55)
    overlay = Image.composite(tinted, manipulated, binary_mask)

    panels = [
        make_panel(original, "1. Authentic original"),
        make_panel(manipulated, "2. Manipulated image"),
        make_panel(mask, "3. Ground-truth mask"),
        make_panel(overlay, "4. Red mask overlay"),
    ]

    footer_height = 64
    preview = Image.new(
        "RGB",
        (sum(panel.width for panel in panels), panels[0].height + footer_height),
        (242, 245, 250),
    )
    cursor = 0
    for panel in panels:
        preview.paste(panel, (cursor, 0))
        cursor += panel.width

    draw = ImageDraw.Draw(preview)
    footer = (
        f"Group: {sample.group_id}   Manipulated file: {sample.image_path.name}   "
        f"Ground-truth manipulated area: {edited_percent:.2f}%"
    )
    try:
        footer_font = ImageFont.load_default(size=18)
    except TypeError:
        footer_font = ImageFont.load_default()
    draw.text((20, panels[0].height + 20), footer, fill=(20, 32, 55), font=footer_font)

    PREVIEW_PATH.parent.mkdir(parents=True, exist_ok=True)
    preview.save(PREVIEW_PATH)


def audit_dataset(groups: list[ImageGroup]) -> dict[str, object]:
    """Validate images, masks, dimensions, and binary mask values."""

    corrupt_files: list[str] = []
    missing_masks: list[str] = []
    dimension_mismatches: list[str] = []
    soft_masks: list[dict[str, object]] = []
    area_records: list[tuple[float, ManipulatedSample]] = []

    for group in groups:
        try:
            load_image(group.original_path, "RGB")
        except Exception as error:  # Pillow raises several format-specific errors.
            corrupt_files.append(f"{group.original_path}: {error}")

        for sample in group.manipulated_samples:
            if not sample.mask_path.is_file():
                missing_masks.append(str(sample.mask_path))
                continue

            try:
                manipulated = load_image(sample.image_path, "RGB")
                mask = load_image(sample.mask_path, "L")
            except Exception as error:
                corrupt_files.append(f"{sample.image_path}: {error}")
                continue

            if manipulated.size != mask.size:
                dimension_mismatches.append(
                    f"{sample.image_path}={manipulated.size}, "
                    f"{sample.mask_path}={mask.size}"
                )
                continue

            mask_array = np.asarray(mask)
            unique_values = set(np.unique(mask_array).tolist())
            if not unique_values.issubset({0, 255}):
                soft_masks.append(
                    {
                        "path": str(sample.mask_path),
                        "unique_value_count": len(unique_values),
                        "minimum": min(unique_values),
                        "maximum": max(unique_values),
                    }
                )

            edited_percent = float(
                np.count_nonzero(mask_array >= 128) / mask_array.size * 100
            )
            area_records.append((edited_percent, sample))

    area_values = [record[0] for record in area_records]
    median_area = statistics.median(area_values) if area_values else 0.0

    if area_records:
        preview_area, preview_sample = min(
            area_records,
            key=lambda record: abs(record[0] - median_area),
        )
        create_preview(preview_sample, preview_area)
        preview_description = {
            "group_id": preview_sample.group_id,
            "image": preview_sample.image_path.name,
            "manipulated_area_percent": round(preview_area, 4),
        }
    else:
        preview_description = None

    manipulated_count = sum(len(group.manipulated_samples) for group in groups)
    report: dict[str, object] = {
        "dataset_root": str(DATASET_ROOT),
        "group_count": len(groups),
        "original_count": len(groups),
        "manipulated_count": manipulated_count,
        "mask_count": len(area_records),
        "missing_masks": missing_masks,
        "corrupt_files": corrupt_files,
        "dimension_mismatches": dimension_mismatches,
        "soft_mask_count": len(soft_masks),
        "soft_masks": soft_masks,
        "manipulated_area_percent": {
            "minimum": round(min(area_values), 4) if area_values else None,
            "median": round(median_area, 4) if area_values else None,
            "mean": round(statistics.fmean(area_values), 4) if area_values else None,
            "maximum": round(max(area_values), 4) if area_values else None,
        },
        "preview": preview_description,
        "valid": not any(
            [
                missing_masks,
                corrupt_files,
                dimension_mismatches,
            ]
        ),
    }
    return report


def main() -> None:
    groups = discover_groups(DATASET_ROOT)
    report = audit_dataset(groups)

    AUDIT_PATH.parent.mkdir(parents=True, exist_ok=True)
    AUDIT_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")

    print(f"Groups: {report['group_count']}")
    print(f"Originals: {report['original_count']}")
    print(f"Manipulated images: {report['manipulated_count']}")
    print(f"Validated masks: {report['mask_count']}")
    print(f"Dataset valid: {report['valid']}")
    print(f"Audit report: {AUDIT_PATH}")
    print(f"Preview image: {PREVIEW_PATH}")

    if not report["valid"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
