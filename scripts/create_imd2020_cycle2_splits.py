"""Create a fresh confirmatory IMD2020 split for the second model cycle."""

from __future__ import annotations

import csv
import hashlib
import json
import random
from collections import Counter
from pathlib import Path

from create_imd2020_splits import FIELDNAMES, rows_for_groups
from imd2020_dataset import discover_groups


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATASET_ROOT = PROJECT_ROOT / "dataset" / "raw" / "imd2020" / "extracted"
AUTHENTIC_ROOT = PROJECT_ROOT / "dataset" / "raw" / "imd2020" / "real_images_extracted"
OUTPUT_ROOT = PROJECT_ROOT / "dataset" / "splits" / "imd2020_cycle2_diverse"
RANDOM_SEED = 20261203
TRAIN_RATIO = 0.70
VALIDATION_RATIO = 0.15
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png"}


def project_relative(path: Path) -> str:
    return path.resolve().relative_to(PROJECT_ROOT.resolve()).as_posix()


def external_authentic_row(path: Path, split_name: str) -> dict[str, object]:
    relative = project_relative(path)
    identifier = hashlib.sha256(relative.encode("utf-8")).hexdigest()[:16]
    return {
        "split": split_name,
        "group_id": f"official_real_{identifier}",
        "sample_id": f"official_real_{identifier}",
        "image_path": relative,
        "mask_path": "",
        "original_path": relative,
        "label": 0,
        "label_name": "authentic",
    }


def write_csv(path: Path, rows: list[dict[str, object]]) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(rows)
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    groups = discover_groups(DATASET_ROOT)
    shuffled_groups = groups.copy()
    random.Random(RANDOM_SEED).shuffle(shuffled_groups)
    train_count = round(len(groups) * TRAIN_RATIO)
    validation_count = round(len(groups) * VALIDATION_RATIO)
    selected_groups = {
        "train": shuffled_groups[:train_count],
        "validation": shuffled_groups[train_count : train_count + validation_count],
        "test": shuffled_groups[train_count + validation_count :],
    }
    group_sets = {
        name: {group.group_id for group in split_groups}
        for name, split_groups in selected_groups.items()
    }
    if (
        group_sets["train"] & group_sets["validation"]
        or group_sets["train"] & group_sets["test"]
        or group_sets["validation"] & group_sets["test"]
    ):
        raise RuntimeError("Group leakage detected in cycle-two split")

    base_rows = {
        name: rows_for_groups(split_groups, name)
        for name, split_groups in selected_groups.items()
    }
    authentic_paths = sorted(
        path
        for path in AUTHENTIC_ROOT.rglob("*")
        if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS
    )
    if len(authentic_paths) != 35_000:
        raise RuntimeError(f"Expected 35,000 authentic images, found {len(authentic_paths)}")
    random.Random(RANDOM_SEED).shuffle(authentic_paths)

    cursor = 0
    split_rows: dict[str, list[dict[str, object]]] = {}
    for split_name in ("validation", "test"):
        rows = base_rows[split_name]
        counts = Counter(int(row["label"]) for row in rows)
        required = counts[1] - counts[0]
        selected = authentic_paths[cursor : cursor + required]
        cursor += required
        split_rows[split_name] = rows + [
            external_authentic_row(path, split_name) for path in selected
        ]

    split_rows["train"] = base_rows["train"] + [
        external_authentic_row(path, "train")
        for path in authentic_paths[cursor:]
    ]

    path_sets = {
        name: {str(row["image_path"]) for row in rows}
        for name, rows in split_rows.items()
    }
    if any(len(path_sets[name]) != len(split_rows[name]) for name in split_rows):
        raise RuntimeError("A cycle-two split contains duplicate image paths")
    if (
        path_sets["train"] & path_sets["validation"]
        or path_sets["train"] & path_sets["test"]
        or path_sets["validation"] & path_sets["test"]
    ):
        raise RuntimeError("Image leakage detected in cycle-two split")

    summary: dict[str, object] = {
        "random_seed": RANDOM_SEED,
        "strategy": (
            "fresh group split; balanced validation/test; all remaining verified "
            "authentic images rotated through training with balanced-epoch sampler"
        ),
        "fresh_model_required": True,
        "splits": {},
    }
    for split_name in ("train", "validation", "test"):
        rows = split_rows[split_name]
        counts = Counter(int(row["label"]) for row in rows)
        if split_name != "train" and counts[0] != counts[1]:
            raise RuntimeError(f"{split_name} is not balanced: {counts}")
        digest = write_csv(OUTPUT_ROOT / f"{split_name}.csv", rows)
        summary["splits"][split_name] = {  # type: ignore[index]
            "groups": len(selected_groups[split_name]),
            "rows": len(rows),
            "authentic": counts[0],
            "manipulated": counts[1],
            "sha256": digest,
        }

    (OUTPUT_ROOT / "split_summary.json").write_text(
        json.dumps(summary, indent=2),
        encoding="utf-8",
    )
    print(json.dumps(summary, indent=2))
    print(f"Cycle-two CSV files written to: {OUTPUT_ROOT}")


if __name__ == "__main__":
    main()
