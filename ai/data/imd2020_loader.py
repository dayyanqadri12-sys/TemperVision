"""PyTorch Dataset and DataLoader helpers for the prepared IMD2020 CSV files."""

from __future__ import annotations

import csv
from io import BytesIO
from pathlib import Path
from typing import TypedDict

import numpy as np
import torch
from PIL import Image
from torch.utils.data import DataLoader, Dataset


class DatasetRow(TypedDict):
    split: str
    group_id: str
    sample_id: str
    image_path: str
    mask_path: str
    original_path: str
    label: str
    label_name: str


class IMD2020Sample(TypedDict):
    image: torch.Tensor
    mask: torch.Tensor
    label: torch.Tensor
    edited_percent: torch.Tensor
    split: str
    group_id: str
    sample_id: str
    image_path: str
    mask_path: str


class IMD2020Dataset(Dataset[IMD2020Sample]):
    """Load images, masks, and labels described by one prepared split CSV.

    Images are resized to ``image_size`` and converted to float tensors in the
    range 0..1 with shape ``[3, height, width]``. Masks are resized with nearest
    neighbour interpolation, thresholded at 128, and returned with shape
    ``[1, height, width]``. Authentic rows receive an all-zero mask.
    """

    REQUIRED_COLUMNS = {
        "split",
        "group_id",
        "sample_id",
        "image_path",
        "mask_path",
        "original_path",
        "label",
        "label_name",
    }

    def __init__(
        self,
        csv_path: Path | str,
        project_root: Path | str,
        image_size: tuple[int, int] = (256, 256),
        augment: bool = False,
        forensic_augment: bool = False,
    ) -> None:
        self.csv_path = Path(csv_path).resolve()
        self.project_root = Path(project_root).resolve()
        self.image_size = image_size
        self.augment = augment
        self.forensic_augment = forensic_augment

        if not self.csv_path.is_file():
            raise FileNotFoundError(f"Split CSV does not exist: {self.csv_path}")
        if image_size[0] <= 0 or image_size[1] <= 0:
            raise ValueError(f"Image dimensions must be positive: {image_size}")

        with self.csv_path.open(newline="", encoding="utf-8") as csv_file:
            reader = csv.DictReader(csv_file)
            columns = set(reader.fieldnames or [])
            missing_columns = self.REQUIRED_COLUMNS - columns
            if missing_columns:
                raise ValueError(
                    f"{self.csv_path} is missing columns: {sorted(missing_columns)}"
                )
            self.rows: list[DatasetRow] = list(reader)  # type: ignore[assignment]

        if not self.rows:
            raise ValueError(f"Split CSV has no data rows: {self.csv_path}")

    def __len__(self) -> int:
        return len(self.rows)

    def resolve_project_path(self, relative_path: str) -> Path:
        """Resolve a CSV path and ensure it stays inside the project folder."""

        resolved = (self.project_root / relative_path).resolve()
        try:
            resolved.relative_to(self.project_root)
        except ValueError as error:
            raise ValueError(f"CSV path leaves the project folder: {relative_path}") from error
        return resolved

    def load_image_tensor(self, image_path: Path) -> torch.Tensor:
        with Image.open(image_path) as image_file:
            image = image_file.convert("RGB").resize(
                self.image_size,
                Image.Resampling.BILINEAR,
            )
            if self.forensic_augment and torch.rand(()) < 0.30:
                buffer = BytesIO()
                quality = int(torch.randint(70, 96, (1,)).item())
                image.save(buffer, format="JPEG", quality=quality)
                buffer.seek(0)
                with Image.open(buffer) as recompressed:
                    image_array = (
                        np.asarray(recompressed.convert("RGB"), dtype=np.float32)
                        / 255.0
                    )
            else:
                image_array = np.asarray(image, dtype=np.float32) / 255.0

        channel_first = np.ascontiguousarray(image_array.transpose(2, 0, 1))
        return torch.from_numpy(channel_first)

    def load_mask_tensor(self, mask_path: Path | None) -> torch.Tensor:
        width, height = self.image_size

        if mask_path is None:
            return torch.zeros((1, height, width), dtype=torch.float32)

        with Image.open(mask_path) as mask_file:
            mask = mask_file.convert("L").resize(
                self.image_size,
                Image.Resampling.NEAREST,
            )
            mask_array = np.asarray(mask, dtype=np.uint8)

        binary_mask = np.ascontiguousarray((mask_array >= 128).astype(np.float32))
        return torch.from_numpy(binary_mask).unsqueeze(0)

    def __getitem__(self, index: int) -> IMD2020Sample:
        row = self.rows[index]
        label = int(row["label"])
        if label not in {0, 1}:
            raise ValueError(f"Unsupported label {label} in row {index}")

        image_path = self.resolve_project_path(row["image_path"])
        if not image_path.is_file():
            raise FileNotFoundError(f"Image does not exist: {image_path}")

        mask_path: Path | None = None
        if row["mask_path"]:
            mask_path = self.resolve_project_path(row["mask_path"])
            if not mask_path.is_file():
                raise FileNotFoundError(f"Mask does not exist: {mask_path}")
        elif label == 1:
            raise ValueError(f"Manipulated row {index} does not provide a mask path")

        image_tensor = self.load_image_tensor(image_path)
        mask_tensor = self.load_mask_tensor(mask_path)
        if self.augment or self.forensic_augment:
            if torch.rand(()) < 0.5:
                image_tensor = torch.flip(image_tensor, dims=(2,))
                mask_tensor = torch.flip(mask_tensor, dims=(2,))
            if torch.rand(()) < 0.5:
                image_tensor = torch.flip(image_tensor, dims=(1,))
                mask_tensor = torch.flip(mask_tensor, dims=(1,))
        if self.forensic_augment:
            rotation_count = int(torch.randint(0, 4, (1,)).item())
            if rotation_count:
                image_tensor = torch.rot90(
                    image_tensor,
                    rotation_count,
                    dims=(1, 2),
                )
                mask_tensor = torch.rot90(
                    mask_tensor,
                    rotation_count,
                    dims=(1, 2),
                )
            if torch.rand(()) < 0.25:
                contrast = 0.90 + float(torch.rand(())) * 0.20
                channel_mean = image_tensor.mean(dim=(1, 2), keepdim=True)
                image_tensor = (
                    (image_tensor - channel_mean) * contrast + channel_mean
                ).clamp(0.0, 1.0)
            if torch.rand(()) < 0.20:
                noise_std = 0.003 + float(torch.rand(())) * 0.009
                image_tensor = (
                    image_tensor + torch.randn_like(image_tensor) * noise_std
                ).clamp(0.0, 1.0)
        edited_percent = mask_tensor.mean() * 100.0

        return {
            "image": image_tensor,
            "mask": mask_tensor,
            "label": torch.tensor(label, dtype=torch.long),
            "edited_percent": edited_percent,
            "split": row["split"],
            "group_id": row["group_id"],
            "sample_id": row["sample_id"],
            "image_path": row["image_path"],
            "mask_path": row["mask_path"],
        }


class IMD2020PatchDataset(IMD2020Dataset):
    """Train on detailed square crops while retaining CSV-level sampling.

    Manipulated rows usually receive a crop containing a ground-truth edited
    pixel. A smaller fraction uses a random crop so the model also sees hard
    negative background from manipulated source images.
    """

    def __init__(
        self,
        csv_path: Path | str,
        project_root: Path | str,
        *,
        patch_size: int = 256,
        canvas_size: int = 512,
        positive_crop_probability: float = 0.8,
        forensic_augment: bool = True,
    ) -> None:
        if canvas_size < patch_size:
            raise ValueError("canvas_size must be at least patch_size")
        if not 0.0 <= positive_crop_probability <= 1.0:
            raise ValueError("positive_crop_probability must be between 0 and 1")
        super().__init__(
            csv_path,
            project_root,
            image_size=(patch_size, patch_size),
            forensic_augment=forensic_augment,
        )
        self.patch_size = patch_size
        self.canvas_size = canvas_size
        self.positive_crop_probability = positive_crop_probability

    def __getitem__(self, index: int) -> IMD2020Sample:
        row = self.rows[index]
        label = int(row["label"])
        image_path = self.resolve_project_path(row["image_path"])
        if not image_path.is_file():
            raise FileNotFoundError(f"Image does not exist: {image_path}")
        with Image.open(image_path) as image_file:
            image = image_file.convert("RGB").resize(
                (self.canvas_size, self.canvas_size),
                Image.Resampling.BILINEAR,
            )

        mask_path: Path | None = None
        if row["mask_path"]:
            mask_path = self.resolve_project_path(row["mask_path"])
            if not mask_path.is_file():
                raise FileNotFoundError(f"Mask does not exist: {mask_path}")
            with Image.open(mask_path) as mask_file:
                mask = mask_file.convert("L").resize(
                    (self.canvas_size, self.canvas_size),
                    Image.Resampling.NEAREST,
                )
            mask_array = np.asarray(mask, dtype=np.uint8) >= 128
        elif label == 1:
            raise ValueError(f"Manipulated row {index} does not provide a mask path")
        else:
            mask_array = np.zeros(
                (self.canvas_size, self.canvas_size),
                dtype=np.bool_,
            )

        maximum_offset = self.canvas_size - self.patch_size
        use_positive_crop = (
            label == 1
            and mask_array.any()
            and float(torch.rand(())) < self.positive_crop_probability
        )
        if use_positive_crop:
            y_coordinates, x_coordinates = np.nonzero(mask_array)
            selected = int(torch.randint(0, len(x_coordinates), (1,)).item())
            x_coordinate = int(x_coordinates[selected])
            y_coordinate = int(y_coordinates[selected])
            x_position = int(torch.randint(0, self.patch_size, (1,)).item())
            y_position = int(torch.randint(0, self.patch_size, (1,)).item())
            left = min(max(x_coordinate - x_position, 0), maximum_offset)
            top = min(max(y_coordinate - y_position, 0), maximum_offset)
        else:
            left = int(torch.randint(0, maximum_offset + 1, (1,)).item())
            top = int(torch.randint(0, maximum_offset + 1, (1,)).item())
        box = (left, top, left + self.patch_size, top + self.patch_size)
        image = image.crop(box)
        mask_crop = mask_array[
            top : top + self.patch_size,
            left : left + self.patch_size,
        ]

        if self.forensic_augment and torch.rand(()) < 0.30:
            buffer = BytesIO()
            quality = int(torch.randint(70, 96, (1,)).item())
            image.save(buffer, format="JPEG", quality=quality)
            buffer.seek(0)
            with Image.open(buffer) as recompressed:
                image_array = (
                    np.asarray(recompressed.convert("RGB"), dtype=np.float32)
                    / 255.0
                )
        else:
            image_array = np.asarray(image, dtype=np.float32) / 255.0
        image_tensor = torch.from_numpy(
            np.ascontiguousarray(image_array.transpose(2, 0, 1))
        )
        mask_tensor = torch.from_numpy(
            np.ascontiguousarray(mask_crop.astype(np.float32))
        ).unsqueeze(0)

        if torch.rand(()) < 0.5:
            image_tensor = torch.flip(image_tensor, dims=(2,))
            mask_tensor = torch.flip(mask_tensor, dims=(2,))
        if torch.rand(()) < 0.5:
            image_tensor = torch.flip(image_tensor, dims=(1,))
            mask_tensor = torch.flip(mask_tensor, dims=(1,))
        rotation_count = int(torch.randint(0, 4, (1,)).item())
        if rotation_count:
            image_tensor = torch.rot90(image_tensor, rotation_count, dims=(1, 2))
            mask_tensor = torch.rot90(mask_tensor, rotation_count, dims=(1, 2))
        if torch.rand(()) < 0.25:
            contrast = 0.90 + float(torch.rand(())) * 0.20
            channel_mean = image_tensor.mean(dim=(1, 2), keepdim=True)
            image_tensor = (
                (image_tensor - channel_mean) * contrast + channel_mean
            ).clamp(0.0, 1.0)
        if torch.rand(()) < 0.20:
            noise_std = 0.003 + float(torch.rand(())) * 0.009
            image_tensor = (
                image_tensor + torch.randn_like(image_tensor) * noise_std
            ).clamp(0.0, 1.0)
        edited_percent = mask_tensor.mean() * 100.0
        return {
            "image": image_tensor,
            "mask": mask_tensor,
            "label": torch.tensor(label, dtype=torch.long),
            "edited_percent": edited_percent,
            "split": row["split"],
            "group_id": row["group_id"],
            "sample_id": row["sample_id"],
            "image_path": row["image_path"],
            "mask_path": row["mask_path"],
        }


def create_dataloader(
    csv_path: Path | str,
    project_root: Path | str,
    *,
    image_size: tuple[int, int] = (256, 256),
    batch_size: int = 8,
    shuffle: bool = False,
    num_workers: int = 0,
    augment: bool = False,
    forensic_augment: bool = False,
) -> DataLoader[IMD2020Sample]:
    """Create a DataLoader for one IMD2020 split.

    ``num_workers=0`` is the beginner-friendly Windows default: loading happens
    in the main Python process, which makes errors easier to read and debug.
    """

    dataset = IMD2020Dataset(
        csv_path=csv_path,
        project_root=project_root,
        image_size=image_size,
        augment=augment,
        forensic_augment=forensic_augment,
    )
    return DataLoader(
        dataset,
        batch_size=batch_size,
        shuffle=shuffle,
        num_workers=num_workers,
    )
