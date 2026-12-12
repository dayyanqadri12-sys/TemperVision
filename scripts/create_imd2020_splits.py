"""Create leakage-safe train, validation, and test CSV files for IMD2020."""

from __future__ import annotations

import csv
import json
import random
from collections import Counter
from pathlib import Path

from imd2020_dataset import ImageGroup, discover_groups, project_relative


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATASET_ROOT = PROJECT_ROOT / "dataset" / "raw" / "imd2020" / "extracted"
SPLIT_ROOT = PROJECT_ROOT / "dataset" / "splits" / "imd2020"
RANDOM_SEED = 42
TRAIN_RATIO = 0.70
VALIDATION_RATIO = 0.15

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


def rows_for_groups(groups: list[ImageGroup], split_name: str) -> list[dict[str, object]]:
    """Create one authentic row plus all manipulated rows for each group."""

    rows: list[dict[str, object]] = []

    for group in sorted(groups, key=lambda item: item.group_id):
        original_relative = project_relative(group.original_path, PROJECT_ROOT)
        rows.append(
            {
                "split": split_name,
                "group_id": group.group_id,
                "sample_id": group.original_path.stem,
                "image_path": original_relative,
                "mask_path": "",
                "original_path": original_relative,
                "label": 0,
                "label_name": "authentic",
            }
        )

        for sample in group.manipulated_samples:
            rows.append(
                {
                    "split": split_name,
                    "group_id": group.group_id,
                    "sample_id": sample.image_path.stem,
                    "image_path": project_relative(sample.image_path, PROJECT_ROOT),
                    "mask_path": project_relative(sample.mask_path, PROJECT_ROOT),
                    "original_path": original_relative,
                    "label": 1,
                    "label_name": "manipulated",
                }
            )

    return rows


def write_csv(path: Path, rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    groups = discover_groups(DATASET_ROOT)
    shuffled_groups = groups.copy()
    random.Random(RANDOM_SEED).shuffle(shuffled_groups)

    train_count = round(len(groups) * TRAIN_RATIO)
    validation_count = round(len(groups) * VALIDATION_RATIO)

    split_groups = {
        "train": shuffled_groups[:train_count],
        "validation": shuffled_groups[train_count : train_count + validation_count],
        "test": shuffled_groups[train_count + validation_count :],
    }

    group_sets = {
        name: {group.group_id for group in selected_groups}
        for name, selected_groups in split_groups.items()
    }
    if (
        group_sets["train"] & group_sets["validation"]
        or group_sets["train"] & group_sets["test"]
        or group_sets["validation"] & group_sets["test"]
    ):
        raise RuntimeError("A group was assigned to more than one dataset split.")

    summary: dict[str, object] = {
        "random_seed": RANDOM_SEED,
        "strategy": "grouped split by original image to prevent data leakage",
        "splits": {},
    }

    for split_name, selected_groups in split_groups.items():
        rows = rows_for_groups(selected_groups, split_name)
        write_csv(SPLIT_ROOT / f"{split_name}.csv", rows)
        label_counts = Counter(row["label_name"] for row in rows)
        summary["splits"][split_name] = {
            "groups": len(selected_groups),
            "rows": len(rows),
            "authentic": label_counts["authentic"],
            "manipulated": label_counts["manipulated"],
        }

    SPLIT_ROOT.mkdir(parents=True, exist_ok=True)
    (SPLIT_ROOT / "split_summary.json").write_text(
        json.dumps(summary, indent=2),
        encoding="utf-8",
    )

    print(json.dumps(summary, indent=2))
    print(f"CSV files written to: {SPLIT_ROOT}")


if __name__ == "__main__":
    main()
