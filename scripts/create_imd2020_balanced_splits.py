"""Create leakage-safe, class-balanced IMD2020 CSV splits.

The original grouped IMD2020 splits stay unchanged. This script adds verified
images from the official 35,000-image authentic collection until each split
contains the same number of authentic and manipulated rows.
"""

from __future__ import annotations

import csv
import hashlib
import json
import random
from collections import Counter
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SOURCE_SPLIT_ROOT = PROJECT_ROOT / "dataset" / "splits" / "imd2020"
OUTPUT_SPLIT_ROOT = PROJECT_ROOT / "dataset" / "splits" / "imd2020_balanced"
AUTHENTIC_ROOT = (
    PROJECT_ROOT / "dataset" / "raw" / "imd2020" / "real_images_extracted"
)
PREPARATION_STATUS = AUTHENTIC_ROOT / "preparation_status.json"
RANDOM_SEED = 42
SPLIT_NAMES = ("train", "validation", "test")
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png"}
FIELDNAMES = [
    "split",
    "group_id",
    "sample_id",
    "image_path",
    "mask_path",
    "original_path",
    "label",
    "label_name",
]


def project_relative(path: Path) -> str:
    """Return a stable forward-slash path relative to the project root."""

    return path.resolve().relative_to(PROJECT_ROOT.resolve()).as_posix()


def load_source_rows(split_name: str) -> list[dict[str, str]]:
    path = SOURCE_SPLIT_ROOT / f"{split_name}.csv"
    with path.open(newline="", encoding="utf-8") as csv_file:
        reader = csv.DictReader(csv_file)
        if reader.fieldnames != FIELDNAMES:
            raise ValueError(f"Unexpected columns in {path}: {reader.fieldnames}")
        rows = list(reader)
    if not rows:
        raise ValueError(f"Source split is empty: {path}")
    return rows


def require_completed_preparation() -> dict[str, object]:
    if not PREPARATION_STATUS.is_file():
        raise FileNotFoundError(
            "Authentic-image preparation has not completed: "
            f"{PREPARATION_STATUS}"
        )
    status = json.loads(PREPARATION_STATUS.read_text(encoding="utf-8"))
    audit = status.get("audit", {})
    if (
        status.get("state") != "Completed"
        or audit.get("corrupt_image_count") != 0
        or not audit.get("expected_count_matches")
    ):
        raise RuntimeError(
            "Authentic-image preparation did not pass every audit: "
            f"{PREPARATION_STATUS}"
        )
    return status


def discover_authentic_images() -> list[Path]:
    images = sorted(
        path
        for path in AUTHENTIC_ROOT.rglob("*")
        if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS
    )
    if len(images) != 35_000:
        raise RuntimeError(
            f"Expected 35,000 verified authentic images, found {len(images)}"
        )
    return images


def authentic_row(image_path: Path, split_name: str) -> dict[str, str]:
    relative_path = project_relative(image_path)
    identifier = hashlib.sha256(relative_path.encode("utf-8")).hexdigest()[:16]
    return {
        "split": split_name,
        "group_id": f"official_real_{identifier}",
        "sample_id": f"official_real_{identifier}",
        "image_path": relative_path,
        "mask_path": "",
        "original_path": relative_path,
        "label": "0",
        "label_name": "authentic",
    }


def write_csv(path: Path, rows: list[dict[str, str]]) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(rows)
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    preparation = require_completed_preparation()
    authentic_images = discover_authentic_images()
    random.Random(RANDOM_SEED).shuffle(authentic_images)

    source_rows = {name: load_source_rows(name) for name in SPLIT_NAMES}
    additions_required: dict[str, int] = {}
    for split_name, rows in source_rows.items():
        counts = Counter(row["label"] for row in rows)
        additions_required[split_name] = counts["1"] - counts["0"]
        if additions_required[split_name] < 0:
            raise RuntimeError(
                f"{split_name} already has more authentic than manipulated rows"
            )

    required_total = sum(additions_required.values())
    if required_total > len(authentic_images):
        raise RuntimeError(
            f"Need {required_total} authentic images, found {len(authentic_images)}"
        )

    cursor = 0
    used_paths: set[str] = set()
    summary: dict[str, object] = {
        "random_seed": RANDOM_SEED,
        "strategy": (
            "preserve original group splits and add disjoint official authentic "
            "images until both classes are equal"
        ),
        "source_split_root": project_relative(SOURCE_SPLIT_ROOT),
        "authentic_source_root": project_relative(AUTHENTIC_ROOT),
        "verified_authentic_images": preparation["audit"]["image_count"],  # type: ignore[index]
        "splits": {},
    }

    for split_name in SPLIT_NAMES:
        addition_count = additions_required[split_name]
        selected = authentic_images[cursor : cursor + addition_count]
        cursor += addition_count
        additions = [authentic_row(path, split_name) for path in selected]
        rows = source_rows[split_name] + additions

        current_paths = {row["image_path"] for row in rows}
        if len(current_paths) != len(rows):
            raise RuntimeError(f"Duplicate image path inside {split_name} split")
        if used_paths & current_paths:
            raise RuntimeError(f"Image leakage detected in {split_name} split")
        used_paths.update(current_paths)

        counts = Counter(row["label"] for row in rows)
        if counts["0"] != counts["1"]:
            raise RuntimeError(f"Failed to balance {split_name}: {counts}")

        output_path = OUTPUT_SPLIT_ROOT / f"{split_name}.csv"
        digest = write_csv(output_path, rows)
        summary["splits"][split_name] = {  # type: ignore[index]
            "rows": len(rows),
            "authentic": counts["0"],
            "manipulated": counts["1"],
            "added_official_authentic": addition_count,
            "sha256": digest,
        }

    summary_path = OUTPUT_SPLIT_ROOT / "split_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    print(f"Balanced CSV files written to: {OUTPUT_SPLIT_ROOT}")


if __name__ == "__main__":
    main()
