"""Load one IMD2020 training batch and save a mask-overlay preview grid."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import torch
from PIL import Image, ImageDraw, ImageFont


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ai.data import create_dataloader  # noqa: E402


DEFAULT_CSV = PROJECT_ROOT / "dataset" / "splits" / "imd2020" / "train.csv"
DEFAULT_OUTPUT = PROJECT_ROOT / "outputs" / "imd2020_train_batch.png"


def tensor_to_rgb(image_tensor: torch.Tensor) -> np.ndarray:
    image_array = image_tensor.permute(1, 2, 0).cpu().numpy()
    return np.clip(image_array * 255.0, 0, 255).astype(np.uint8)


def make_overlay(image_tensor: torch.Tensor, mask_tensor: torch.Tensor) -> Image.Image:
    image_array = tensor_to_rgb(image_tensor)
    mask_array = mask_tensor.squeeze(0).cpu().numpy() >= 0.5
    overlay = image_array.copy()
    overlay[mask_array] = (
        0.45 * overlay[mask_array] + 0.55 * np.array([255, 30, 30])
    ).astype(np.uint8)
    return Image.fromarray(overlay)


def create_batch_preview(batch: dict[str, object], output_path: Path) -> None:
    images = batch["image"]
    masks = batch["mask"]
    labels = batch["label"]
    edited_percent = batch["edited_percent"]
    sample_ids = batch["sample_id"]

    if not isinstance(images, torch.Tensor):
        raise TypeError("Batch images were not collated into a tensor")
    if not isinstance(masks, torch.Tensor) or not isinstance(labels, torch.Tensor):
        raise TypeError("Batch masks or labels were not collated into tensors")
    if not isinstance(edited_percent, torch.Tensor):
        raise TypeError("Batch percentages were not collated into a tensor")
    if not isinstance(sample_ids, list):
        raise TypeError("Batch sample IDs were not collated into a list")

    columns = 4
    card_width = images.shape[3]
    image_height = images.shape[2]
    header_height = 56
    rows = (images.shape[0] + columns - 1) // columns
    preview = Image.new(
        "RGB",
        (columns * card_width, rows * (image_height + header_height)),
        (235, 239, 247),
    )
    draw = ImageDraw.Draw(preview)
    try:
        font = ImageFont.load_default(size=15)
    except TypeError:
        font = ImageFont.load_default()

    for index in range(images.shape[0]):
        column = index % columns
        row = index // columns
        x = column * card_width
        y = row * (image_height + header_height)
        label_value = int(labels[index].item())
        label_name = "manipulated" if label_value == 1 else "authentic"
        title = f"{sample_ids[index]} | {label_name}"
        subtitle = f"ground-truth mask: {edited_percent[index].item():.2f}%"
        draw.text((x + 8, y + 7), title, fill=(20, 32, 55), font=font)
        draw.text((x + 8, y + 30), subtitle, fill=(61, 78, 108), font=font)
        overlay = make_overlay(images[index], masks[index])
        preview.paste(overlay, (x, y + header_height))

    output_path.parent.mkdir(parents=True, exist_ok=True)
    preview.save(output_path)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, default=DEFAULT_CSV)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--image-size", type=int, default=256)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    loader = create_dataloader(
        csv_path=args.csv,
        project_root=PROJECT_ROOT,
        image_size=(args.image_size, args.image_size),
        batch_size=args.batch_size,
        shuffle=False,
        num_workers=0,
    )
    batch = next(iter(loader))

    images = batch["image"]
    masks = batch["mask"]
    labels = batch["label"]
    if not isinstance(images, torch.Tensor):
        raise TypeError("Expected image tensor batch")
    if not isinstance(masks, torch.Tensor) or not isinstance(labels, torch.Tensor):
        raise TypeError("Expected mask and label tensor batches")

    mask_values = sorted(torch.unique(masks).tolist())
    if images.shape[1:] != (3, args.image_size, args.image_size):
        raise RuntimeError(f"Unexpected image shape: {tuple(images.shape)}")
    if masks.shape[1:] != (1, args.image_size, args.image_size):
        raise RuntimeError(f"Unexpected mask shape: {tuple(masks.shape)}")
    if images.min().item() < 0.0 or images.max().item() > 1.0:
        raise RuntimeError("Image tensor values are outside the expected 0..1 range")
    if not set(mask_values).issubset({0.0, 1.0}):
        raise RuntimeError(f"Mask tensors are not binary: {mask_values}")

    create_batch_preview(batch, args.output)

    print(f"CSV: {args.csv}")
    print(f"Dataset rows: {len(loader.dataset)}")
    print(f"Image batch shape: {tuple(images.shape)}")
    print(f"Mask batch shape: {tuple(masks.shape)}")
    print(f"Label batch shape: {tuple(labels.shape)}")
    print(f"Image dtype/range: {images.dtype} / {images.min():.3f}..{images.max():.3f}")
    print(f"Mask values: {mask_values}")
    print(f"Labels: {labels.tolist()}")
    print(f"Batch preview: {args.output}")


if __name__ == "__main__":
    main()
