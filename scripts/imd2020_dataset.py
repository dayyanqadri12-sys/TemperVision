"""Shared IMD2020 dataset discovery helpers.

This module only describes how files in IMD2020 are connected. It does not
perform training, preprocessing, or model inference.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png"}


@dataclass(frozen=True)
class ManipulatedSample:
    """One manipulated image and the mask that belongs to it."""

    group_id: str
    image_path: Path
    mask_path: Path
    original_path: Path


@dataclass(frozen=True)
class ImageGroup:
    """An original image and all manipulated versions derived from it."""

    group_id: str
    original_path: Path
    manipulated_samples: tuple[ManipulatedSample, ...]


def discover_groups(dataset_root: Path) -> list[ImageGroup]:
    """Read the extracted IMD2020 folder structure into image groups."""

    dataset_root = dataset_root.resolve()
    if not dataset_root.is_dir():
        raise FileNotFoundError(f"Dataset directory does not exist: {dataset_root}")

    groups: list[ImageGroup] = []

    for group_dir in sorted(
        (path for path in dataset_root.iterdir() if path.is_dir()),
        key=lambda path: path.name,
    ):
        image_files = sorted(
            (
                path
                for path in group_dir.iterdir()
                if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS
            ),
            key=lambda path: path.name,
        )

        originals = [path for path in image_files if path.stem.endswith("_orig")]
        if len(originals) != 1:
            raise ValueError(
                f"Expected exactly one original in {group_dir}, found {len(originals)}"
            )

        original_path = originals[0]
        manipulated_paths = [
            path
            for path in image_files
            if not path.stem.endswith("_orig")
            and not path.stem.endswith("_mask")
        ]

        samples = tuple(
            ManipulatedSample(
                group_id=group_dir.name,
                image_path=image_path,
                mask_path=image_path.with_name(f"{image_path.stem}_mask.png"),
                original_path=original_path,
            )
            for image_path in manipulated_paths
        )

        groups.append(
            ImageGroup(
                group_id=group_dir.name,
                original_path=original_path,
                manipulated_samples=samples,
            )
        )

    if not groups:
        raise ValueError(f"No IMD2020 groups were found in {dataset_root}")

    return groups


def project_relative(path: Path, project_root: Path) -> str:
    """Return a portable, forward-slash path relative to the project root."""

    return path.resolve().relative_to(project_root.resolve()).as_posix()
