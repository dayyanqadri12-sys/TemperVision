"""Extract, audit, and split Columbia data for multi-dataset training."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
import re
import sys
from collections import Counter, defaultdict
from io import BytesIO
from pathlib import Path
from typing import Any

import numpy as np
import pyarrow.parquet as parquet
from PIL import Image


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

DEFAULT_PARQUET = (
    PROJECT_ROOT
    / "dataset"
    / "external"
    / "columbia"
    / "package"
    / "full-00000-of-00001.parquet"
)
DEFAULT_OUTPUT_ROOT = PROJECT_ROOT / "dataset" / "external" / "columbia"
DEFAULT_SPLIT_ROOT = PROJECT_ROOT / "dataset" / "splits" / "columbia_v1"
EXPECTED_COLUMNS = {
    "image",
    "mask",
    "sample_id",
    "label",
    "manipulation",
    "filename_source_id",
    "width",
    "height",
    "has_mask",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--parquet", type=Path, default=DEFAULT_PARQUET)
    parser.add_argument("--output-root", type=Path, default=DEFAULT_OUTPUT_ROOT)
    parser.add_argument("--split-root", type=Path, default=DEFAULT_SPLIT_ROOT)
    parser.add_argument("--validation-fraction", type=float, default=0.20)
    parser.add_argument("--seed", type=int, default=20261204)
    args = parser.parse_args()
    if not 0.0 < args.validation_fraction < 0.5:
        parser.error("--validation-fraction must be between 0 and 0.5")
    return args


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file_handle:
        for chunk in iter(lambda: file_handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def project_path(path: Path) -> str:
    return path.resolve().relative_to(PROJECT_ROOT).as_posix()


def embedded_bytes(value: Any, field_name: str, sample_id: str) -> bytes:
    if not isinstance(value, dict) or not isinstance(value.get("bytes"), bytes):
        raise ValueError(f"{sample_id}: {field_name} has no embedded bytes")
    return value["bytes"]


def safe_name(sample_id: str) -> str:
    stem = Path(sample_id).stem
    sanitized = re.sub(r"[^A-Za-z0-9._-]+", "_", stem).strip("._")
    if not sanitized:
        sanitized = "sample"
    suffix = hashlib.sha256(sample_id.encode("utf-8")).hexdigest()[:10]
    return f"{sanitized}-{suffix}.png"


def validation_groups(
    rows: list[dict[str, Any]],
    label: int,
    validation_fraction: float,
    seed: int,
) -> set[str]:
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        if row["label"] == label:
            groups[row["group_id"]].append(row)
    group_names = sorted(groups)
    random.Random(seed + label).shuffle(group_names)
    target = round(sum(len(groups[name]) for name in group_names) * validation_fraction)
    selected: set[str] = set()
    selected_rows = 0
    for group_name in group_names:
        candidate_rows = selected_rows + len(groups[group_name])
        if abs(candidate_rows - target) <= abs(selected_rows - target):
            selected.add(group_name)
            selected_rows = candidate_rows
    if not selected:
        selected.add(group_names[0])
    return selected


def main() -> None:
    args = parse_args()
    parquet_path = args.parquet.resolve()
    output_root = args.output_root.resolve()
    split_root = args.split_root.resolve()
    if not parquet_path.is_file():
        raise FileNotFoundError(f"Columbia package does not exist: {parquet_path}")
    for destination in (output_root, split_root):
        try:
            destination.relative_to(PROJECT_ROOT)
        except ValueError as error:
            raise ValueError("Output paths must stay inside TamperVision") from error

    parquet_file = parquet.ParquetFile(parquet_path)
    missing = EXPECTED_COLUMNS - set(parquet_file.schema_arrow.names)
    if missing:
        raise ValueError(f"Columbia package is missing columns: {sorted(missing)}")
    if parquet_file.metadata.num_rows != 363:
        raise ValueError(f"Expected 363 Columbia rows, found {parquet_file.metadata.num_rows}")

    image_root = output_root / "images"
    mask_root = output_root / "masks"
    (image_root / "authentic").mkdir(parents=True, exist_ok=True)
    (image_root / "manipulated").mkdir(parents=True, exist_ok=True)
    (mask_root / "manipulated").mkdir(parents=True, exist_ok=True)
    rows: list[dict[str, Any]] = []
    seen_names: set[str] = set()
    label_counts: Counter[int] = Counter()
    manipulation_counts: Counter[str] = Counter()

    for batch in parquet_file.iter_batches(batch_size=8):
        for record in batch.to_pylist():
            sample_id = str(record["sample_id"])
            label = int(record["label"])
            if label not in {0, 1}:
                raise ValueError(f"{sample_id}: unsupported label {label}")
            filename = safe_name(sample_id)
            if filename in seen_names:
                raise ValueError(f"Generated duplicate output name: {filename}")
            seen_names.add(filename)
            image_bytes = embedded_bytes(record["image"], "image", sample_id)
            with Image.open(BytesIO(image_bytes)) as image_file:
                image_file.load()
                image_size = image_file.size
                image_format = image_file.format
            declared_size = (int(record["width"]), int(record["height"]))
            if image_format != "PNG" or image_size != declared_size:
                raise ValueError(
                    f"{sample_id}: invalid PNG or size {image_size} != {declared_size}"
                )
            label_name = "manipulated" if label else "authentic"
            image_path = image_root / label_name / filename
            image_path.write_bytes(image_bytes)
            mask_path: Path | None = None
            mask_sha256: str | None = None
            foreground_pixels = 0
            if label == 1:
                if not record["has_mask"]:
                    raise ValueError(f"{sample_id}: manipulated row has no mask")
                mask_bytes = embedded_bytes(record["mask"], "mask", sample_id)
                with Image.open(BytesIO(mask_bytes)) as mask_file:
                    mask = mask_file.convert("L")
                    if mask.size != image_size:
                        raise ValueError(f"{sample_id}: image and mask dimensions differ")
                    mask_array = np.asarray(mask, dtype=np.uint8)
                foreground_pixels = int((mask_array >= 128).sum())
                if foreground_pixels == 0:
                    raise ValueError(f"{sample_id}: manipulated mask is empty")
                mask_path = mask_root / "manipulated" / filename
                mask_path.write_bytes(mask_bytes)
                mask_sha256 = sha256_bytes(mask_bytes)
                group_id = "columbia-splice-" + hashlib.sha256(
                    sample_id.encode("utf-8")
                ).hexdigest()[:12]
            else:
                if record["has_mask"] or record["mask"] is not None:
                    raise ValueError(f"{sample_id}: authentic row unexpectedly has a mask")
                group_id = f"columbia-auth-{record['filename_source_id']}"
            label_counts[label] += 1
            manipulation_counts[str(record["manipulation"])] += 1
            rows.append(
                {
                    "split": "",
                    "group_id": group_id,
                    "sample_id": f"columbia-{hashlib.sha256(sample_id.encode('utf-8')).hexdigest()[:16]}",
                    "source_sample_id": sample_id,
                    "image_path": project_path(image_path),
                    "mask_path": project_path(mask_path) if mask_path else "",
                    "original_path": "",
                    "label": label,
                    "label_name": label_name,
                    "image_sha256": sha256_bytes(image_bytes),
                    "mask_sha256": mask_sha256,
                    "foreground_pixels": foreground_pixels,
                }
            )

    if label_counts != Counter({0: 183, 1: 180}):
        raise ValueError(f"Unexpected Columbia class counts: {label_counts}")
    validation = validation_groups(
        rows,
        0,
        args.validation_fraction,
        args.seed,
    ) | validation_groups(rows, 1, args.validation_fraction, args.seed)
    for row in rows:
        row["split"] = "validation" if row["group_id"] in validation else "train"

    split_root.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "split",
        "group_id",
        "sample_id",
        "image_path",
        "mask_path",
        "original_path",
        "label",
        "label_name",
    ]
    for split in ("train", "validation"):
        split_rows = sorted(
            (row for row in rows if row["split"] == split),
            key=lambda row: (row["label"], row["sample_id"]),
        )
        with (split_root / f"{split}.csv").open(
            "w",
            newline="",
            encoding="utf-8",
        ) as csv_file:
            writer = csv.DictWriter(csv_file, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(
                {key: row[key] for key in fieldnames} for row in split_rows
            )

    split_counts = Counter((row["split"], row["label"]) for row in rows)
    audit = {
        "status": "passed",
        "dataset": "Columbia Uncompressed Image Splicing Dataset",
        "purpose": "additional training and validation data; never final test data",
        "packaged_source": "https://huggingface.co/datasets/ThaneJoss/Columbia",
        "original_source": "https://www.ee.columbia.edu/ln/dvmm/downloads/authsplcuncmp/",
        "package_note": "832x832 ForgeryVCR-preprocessed PNG release",
        "seed": args.seed,
        "validation_fraction": args.validation_fraction,
        "rows": len(rows),
        "label_counts": {str(key): value for key, value in sorted(label_counts.items())},
        "manipulation_counts": dict(sorted(manipulation_counts.items())),
        "split_counts": {
            f"{split}:{label}": count
            for (split, label), count in sorted(split_counts.items())
        },
        "parquet_path": str(parquet_path),
        "parquet_sha256": sha256_file(parquet_path),
        "train_csv": str(split_root / "train.csv"),
        "train_csv_sha256": sha256_file(split_root / "train.csv"),
        "validation_csv": str(split_root / "validation.csv"),
        "validation_csv_sha256": sha256_file(split_root / "validation.csv"),
        "group_overlap": bool(
            {row["group_id"] for row in rows if row["split"] == "train"}
            & {row["group_id"] for row in rows if row["split"] == "validation"}
        ),
        "empty_manipulated_masks": 0,
        "mask_threshold": 128,
        "files": rows,
    }
    audit_path = output_root / "columbia_audit.json"
    audit_path.write_text(json.dumps(audit, indent=2), encoding="utf-8")
    print(json.dumps({key: value for key, value in audit.items() if key != "files"}, indent=2))
    print(f"Columbia audit: {audit_path}")


if __name__ == "__main__":
    main()
