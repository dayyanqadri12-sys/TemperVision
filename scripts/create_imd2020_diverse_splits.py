"""Create a diverse-training split while preserving balanced validation/test."""

from __future__ import annotations

import csv
import hashlib
import json
from collections import Counter
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
ORIGINAL_SPLIT_ROOT = PROJECT_ROOT / "dataset" / "splits" / "imd2020"
BALANCED_SPLIT_ROOT = PROJECT_ROOT / "dataset" / "splits" / "imd2020_balanced"
OUTPUT_SPLIT_ROOT = PROJECT_ROOT / "dataset" / "splits" / "imd2020_diverse"
AUTHENTIC_ROOT = PROJECT_ROOT / "dataset" / "raw" / "imd2020" / "real_images_extracted"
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


def read_rows(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as csv_file:
        reader = csv.DictReader(csv_file)
        if reader.fieldnames != FIELDNAMES:
            raise ValueError(f"Unexpected columns in {path}: {reader.fieldnames}")
        return list(reader)


def project_relative(path: Path) -> str:
    return path.resolve().relative_to(PROJECT_ROOT.resolve()).as_posix()


def external_authentic_row(path: Path) -> dict[str, str]:
    relative = project_relative(path)
    identifier = hashlib.sha256(relative.encode("utf-8")).hexdigest()[:16]
    return {
        "split": "train",
        "group_id": f"official_real_{identifier}",
        "sample_id": f"official_real_{identifier}",
        "image_path": relative,
        "mask_path": "",
        "original_path": relative,
        "label": "0",
        "label_name": "authentic",
    }


def write_rows(path: Path, rows: list[dict[str, str]]) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(rows)
    return hashlib.sha256(path.read_bytes()).hexdigest()


def describe(rows: list[dict[str, str]], digest: str) -> dict[str, object]:
    counts = Counter(row["label"] for row in rows)
    return {
        "rows": len(rows),
        "authentic": counts["0"],
        "manipulated": counts["1"],
        "sha256": digest,
    }


def main() -> None:
    original_train = read_rows(ORIGINAL_SPLIT_ROOT / "train.csv")
    validation = read_rows(BALANCED_SPLIT_ROOT / "validation.csv")
    test = read_rows(BALANCED_SPLIT_ROOT / "test.csv")
    holdout_paths = {
        row["image_path"]
        for row in [*validation, *test]
        if row["image_path"].startswith(
            "dataset/raw/imd2020/real_images_extracted/"
        )
    }
    authentic_paths = sorted(
        path
        for path in AUTHENTIC_ROOT.rglob("*")
        if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS
    )
    if len(authentic_paths) != 35_000:
        raise RuntimeError(f"Expected 35,000 authentic images, found {len(authentic_paths)}")

    external_train = [
        external_authentic_row(path)
        for path in authentic_paths
        if project_relative(path) not in holdout_paths
    ]
    train = original_train + external_train
    split_rows = {"train": train, "validation": validation, "test": test}

    path_sets = {
        name: {row["image_path"] for row in rows}
        for name, rows in split_rows.items()
    }
    if any(len(path_sets[name]) != len(split_rows[name]) for name in split_rows):
        raise RuntimeError("A split contains duplicate image paths")
    if (
        path_sets["train"] & path_sets["validation"]
        or path_sets["train"] & path_sets["test"]
        or path_sets["validation"] & path_sets["test"]
    ):
        raise RuntimeError("Image leakage detected between diverse splits")

    summary: dict[str, object] = {
        "strategy": (
            "all verified non-holdout authentic images in training; balanced "
            "validation and test unchanged"
        ),
        "recommended_sampler": "balanced-epoch",
        "external_holdout_images": len(holdout_paths),
        "splits": {},
    }
    for name, rows in split_rows.items():
        output = OUTPUT_SPLIT_ROOT / f"{name}.csv"
        digest = write_rows(output, rows)
        summary["splits"][name] = describe(rows, digest)  # type: ignore[index]

    (OUTPUT_SPLIT_ROOT / "split_summary.json").write_text(
        json.dumps(summary, indent=2),
        encoding="utf-8",
    )
    print(json.dumps(summary, indent=2))
    print(f"Diverse CSV files written to: {OUTPUT_SPLIT_ROOT}")


if __name__ == "__main__":
    main()
