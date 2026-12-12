"""Combine IMD2020 and Columbia train/validation rows without leakage."""

from __future__ import annotations

import csv
import hashlib
import json
from collections import Counter
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
IMD_ROOT = PROJECT_ROOT / "dataset" / "splits" / "imd2020_cycle2_diverse"
COLUMBIA_ROOT = PROJECT_ROOT / "dataset" / "splits" / "columbia_v1"
OUTPUT_ROOT = PROJECT_ROOT / "dataset" / "splits" / "multidataset_v1"
REQUIRED_FIELDS = [
    "split",
    "group_id",
    "sample_id",
    "image_path",
    "mask_path",
    "original_path",
    "label",
    "label_name",
]


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file_handle:
        for chunk in iter(lambda: file_handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_rows(path: Path, dataset_name: str, split: str) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as csv_file:
        reader = csv.DictReader(csv_file)
        missing = set(REQUIRED_FIELDS) - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"{path} is missing columns: {sorted(missing)}")
        rows = []
        for source_row in reader:
            row = {key: source_row[key] for key in REQUIRED_FIELDS}
            row["split"] = split
            row["group_id"] = f"{dataset_name}:{row['group_id']}"
            row["sample_id"] = f"{dataset_name}:{row['sample_id']}"
            row["dataset"] = dataset_name
            rows.append(row)
    if not rows:
        raise ValueError(f"{path} has no rows")
    return rows


def main() -> None:
    combined: dict[str, list[dict[str, str]]] = {"train": [], "validation": []}
    for split in combined:
        combined[split].extend(
            read_rows(IMD_ROOT / f"{split}.csv", "imd2020", split)
        )
        combined[split].extend(
            read_rows(COLUMBIA_ROOT / f"{split}.csv", "columbia", split)
        )

    train_images = {row["image_path"] for row in combined["train"]}
    validation_images = {row["image_path"] for row in combined["validation"]}
    overlap = train_images & validation_images
    if overlap:
        raise ValueError(f"Train/validation image overlap detected: {sorted(overlap)[:5]}")
    train_groups = {row["group_id"] for row in combined["train"]}
    validation_groups = {row["group_id"] for row in combined["validation"]}
    group_overlap = train_groups & validation_groups
    if group_overlap:
        raise ValueError(f"Train/validation group overlap: {sorted(group_overlap)[:5]}")

    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    fieldnames = REQUIRED_FIELDS + ["dataset"]
    for split, rows in combined.items():
        rows.sort(key=lambda row: (row["dataset"], row["label"], row["sample_id"]))
        with (OUTPUT_ROOT / f"{split}.csv").open(
            "w",
            newline="",
            encoding="utf-8",
        ) as csv_file:
            writer = csv.DictWriter(csv_file, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)

    counts = Counter(
        (split, row["dataset"], row["label"])
        for split, rows in combined.items()
        for row in rows
    )
    summary = {
        "status": "passed",
        "name": "multidataset_v1",
        "sources": {
            "imd2020": str(IMD_ROOT),
            "columbia": str(COLUMBIA_ROOT),
        },
        "coverage_included": False,
        "train_rows": len(combined["train"]),
        "validation_rows": len(combined["validation"]),
        "counts": {
            f"{split}:{dataset}:{label}": count
            for (split, dataset, label), count in sorted(counts.items())
        },
        "train_validation_image_overlap": 0,
        "train_validation_group_overlap": 0,
        "train_csv_sha256": sha256_file(OUTPUT_ROOT / "train.csv"),
        "validation_csv_sha256": sha256_file(OUTPUT_ROOT / "validation.csv"),
    }
    (OUTPUT_ROOT / "split_summary.json").write_text(
        json.dumps(summary, indent=2),
        encoding="utf-8",
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
