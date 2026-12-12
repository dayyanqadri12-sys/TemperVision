"""Audit mask availability and edited-pixel coverage for segmentation."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import numpy as np
from PIL import Image


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SPLIT_ROOT = PROJECT_ROOT / "dataset" / "splits" / "imd2020_cycle2_diverse"


def audit_split(csv_path: Path) -> dict[str, object]:
    with csv_path.open(newline="", encoding="utf-8") as csv_file:
        rows = list(csv.DictReader(csv_file))

    coverages: list[float] = []
    missing_masks: list[str] = []
    empty_masks = 0
    manipulated_rows = [row for row in rows if row["label"] == "1"]
    for row in manipulated_rows:
        mask_path = PROJECT_ROOT / row["mask_path"]
        if not mask_path.is_file():
            missing_masks.append(str(mask_path))
            continue
        with Image.open(mask_path) as mask_file:
            mask = np.asarray(mask_file.convert("L"), dtype=np.uint8) >= 128
        coverage = float(mask.mean() * 100.0)
        coverages.append(coverage)
        if coverage == 0.0:
            empty_masks += 1

    array = np.asarray(coverages, dtype=np.float64)
    percentiles = (
        {
            str(percentile): float(np.percentile(array, percentile))
            for percentile in (10, 25, 50, 75, 90)
        }
        if len(array)
        else {}
    )
    return {
        "rows": len(rows),
        "authentic_rows": sum(row["label"] == "0" for row in rows),
        "manipulated_rows": len(manipulated_rows),
        "masks_read": len(coverages),
        "missing_mask_count": len(missing_masks),
        "missing_masks": missing_masks,
        "empty_mask_count": empty_masks,
        "edited_percent": {
            "minimum": float(array.min()) if len(array) else None,
            "maximum": float(array.max()) if len(array) else None,
            "mean": float(array.mean()) if len(array) else None,
            "percentiles": percentiles,
        },
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split-root", type=Path, default=DEFAULT_SPLIT_ROOT)
    parser.add_argument("--output", type=Path)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    split_root = args.split_root.resolve()
    report = {
        name: audit_split(split_root / f"{name}.csv")
        for name in ("train", "validation", "test")
    }
    output = args.output or split_root / "segmentation_mask_audit.json"
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    print(f"Mask audit: {output}")


if __name__ == "__main__":
    main()
