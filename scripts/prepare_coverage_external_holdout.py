"""Extract and audit the packaged COVERAGE external evaluation benchmark."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from collections import Counter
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
    / "coverage"
    / "package"
    / "full-00000-of-00001.parquet"
)
DEFAULT_OUTPUT_ROOT = PROJECT_ROOT / "dataset" / "external" / "coverage"
EXPECTED_COLUMNS = {
    "image",
    "mask",
    "sample_id",
    "label",
    "manipulation",
    "source_split",
    "filename_source_id",
    "source_image_path",
    "source_mask_path",
    "width",
    "height",
    "has_mask",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--parquet", type=Path, default=DEFAULT_PARQUET)
    parser.add_argument("--output-root", type=Path, default=DEFAULT_OUTPUT_ROOT)
    return parser.parse_args()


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


def require_embedded_bytes(value: Any, field_name: str, sample_id: str) -> bytes:
    if not isinstance(value, dict) or not isinstance(value.get("bytes"), bytes):
        raise ValueError(f"{sample_id}: {field_name} does not contain embedded bytes")
    return value["bytes"]


def inspect_image(data: bytes, sample_id: str) -> tuple[tuple[int, int], str, str]:
    with Image.open(BytesIO(data)) as image:
        image.load()
        if image.format != "PNG":
            raise ValueError(f"{sample_id}: expected PNG image, received {image.format}")
        return image.size, image.mode, image.format


def inspect_mask(
    data: bytes,
    expected_size: tuple[int, int],
    sample_id: str,
) -> tuple[int, float]:
    with Image.open(BytesIO(data)) as mask_file:
        mask = mask_file.convert("L")
        if mask.size != expected_size:
            raise ValueError(
                f"{sample_id}: image size {expected_size} and mask size {mask.size} differ"
            )
        mask_array = np.asarray(mask, dtype=np.uint8)
    foreground_pixels = int((mask_array >= 128).sum())
    if foreground_pixels == 0:
        raise ValueError(f"{sample_id}: manipulated mask is empty at threshold 128")
    return foreground_pixels, float(foreground_pixels / mask_array.size * 100.0)


def main() -> None:
    args = parse_args()
    parquet_path = args.parquet.resolve()
    output_root = args.output_root.resolve()
    if not parquet_path.is_file():
        raise FileNotFoundError(f"COVERAGE package does not exist: {parquet_path}")
    try:
        output_root.relative_to(PROJECT_ROOT)
    except ValueError as error:
        raise ValueError("Output root must stay inside the TamperVision project") from error

    parquet_file = parquet.ParquetFile(parquet_path)
    columns = set(parquet_file.schema_arrow.names)
    missing_columns = EXPECTED_COLUMNS - columns
    if missing_columns:
        raise ValueError(f"COVERAGE package is missing columns: {sorted(missing_columns)}")
    if parquet_file.metadata.num_rows != 200:
        raise ValueError(
            f"Expected 200 COVERAGE rows, found {parquet_file.metadata.num_rows}"
        )

    image_root = output_root / "images"
    mask_root = output_root / "masks"
    (image_root / "authentic").mkdir(parents=True, exist_ok=True)
    (image_root / "manipulated").mkdir(parents=True, exist_ok=True)
    (mask_root / "manipulated").mkdir(parents=True, exist_ok=True)

    extracted: list[dict[str, Any]] = []
    seen_sample_ids: set[str] = set()
    label_counts: Counter[int] = Counter()
    manipulation_counts: Counter[str] = Counter()
    pair_members: dict[str, set[int]] = {}

    for batch in parquet_file.iter_batches(batch_size=8):
        for record in batch.to_pylist():
            source_id = str(record["filename_source_id"])
            if not source_id.isdigit():
                raise ValueError(f"Unsafe COVERAGE source id: {source_id!r}")
            label = int(record["label"])
            if label not in {0, 1}:
                raise ValueError(f"Unsupported label {label} for source id {source_id}")
            sample_id = str(record["sample_id"])
            if sample_id in seen_sample_ids:
                raise ValueError(f"Duplicate COVERAGE sample id: {sample_id}")
            seen_sample_ids.add(sample_id)
            pair_members.setdefault(source_id, set()).add(label)

            image_bytes = require_embedded_bytes(record["image"], "image", sample_id)
            image_size, image_mode, image_format = inspect_image(image_bytes, sample_id)
            declared_size = (int(record["width"]), int(record["height"]))
            if image_size != declared_size:
                raise ValueError(
                    f"{sample_id}: decoded size {image_size} differs from {declared_size}"
                )

            label_name = "manipulated" if label else "authentic"
            image_path = image_root / label_name / f"{int(source_id):03d}.png"
            image_path.write_bytes(image_bytes)
            mask_path: Path | None = None
            mask_sha256: str | None = None
            foreground_pixels = 0
            edited_percent = 0.0
            if label == 1:
                if not record["has_mask"]:
                    raise ValueError(f"{sample_id}: manipulated row has no mask flag")
                mask_bytes = require_embedded_bytes(record["mask"], "mask", sample_id)
                foreground_pixels, edited_percent = inspect_mask(
                    mask_bytes,
                    image_size,
                    sample_id,
                )
                mask_path = mask_root / "manipulated" / f"{int(source_id):03d}.png"
                mask_path.write_bytes(mask_bytes)
                mask_sha256 = sha256_bytes(mask_bytes)
            elif record["has_mask"] or record["mask"] is not None:
                raise ValueError(f"{sample_id}: authentic row unexpectedly contains a mask")

            label_counts[label] += 1
            manipulation_counts[str(record["manipulation"])] += 1
            extracted.append(
                {
                    "source_id": source_id,
                    "sample_id": sample_id,
                    "label": label,
                    "label_name": label_name,
                    "manipulation": str(record["manipulation"]),
                    "image_path": image_path,
                    "mask_path": mask_path,
                    "image_size": image_size,
                    "image_mode": image_mode,
                    "image_format": image_format,
                    "image_sha256": sha256_bytes(image_bytes),
                    "mask_sha256": mask_sha256,
                    "foreground_pixels": foreground_pixels,
                    "edited_percent": edited_percent,
                }
            )

    if label_counts != Counter({0: 100, 1: 100}):
        raise ValueError(f"Expected 100 authentic and 100 manipulated rows: {label_counts}")
    invalid_pairs = {
        source_id: labels
        for source_id, labels in pair_members.items()
        if labels != {0, 1}
    }
    if len(pair_members) != 100 or invalid_pairs:
        raise ValueError(
            f"Expected 100 complete authentic/manipulated pairs; invalid={invalid_pairs}"
        )

    manifest_path = output_root / "coverage_external_holdout.csv"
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
    extracted.sort(key=lambda row: (int(row["source_id"]), int(row["label"])))
    with manifest_path.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=fieldnames)
        writer.writeheader()
        for record in extracted:
            source_id = int(record["source_id"])
            original_path = image_root / "authentic" / f"{source_id:03d}.png"
            writer.writerow(
                {
                    "split": "external_holdout",
                    "group_id": f"coverage-{source_id:03d}",
                    "sample_id": f"coverage-{source_id:03d}-{record['label_name']}",
                    "image_path": project_path(record["image_path"]),
                    "mask_path": (
                        project_path(record["mask_path"])
                        if record["mask_path"] is not None
                        else ""
                    ),
                    "original_path": project_path(original_path),
                    "label": record["label"],
                    "label_name": record["label_name"],
                }
            )

    audit_path = output_root / "coverage_audit.json"
    audit = {
        "status": "passed",
        "dataset": "COVERAGE",
        "purpose": "external holdout; not used for training or threshold selection",
        "original_source": "https://github.com/wenbihan/coverage",
        "packaged_source": "https://huggingface.co/datasets/ThaneJoss/COVERAGE",
        "package_note": "832x832 ForgeryVCR-preprocessed PNG release",
        "usage_terms": "Non-commercial research use; cite the original COVERAGE paper.",
        "parquet_path": str(parquet_path),
        "parquet_sha256": sha256_file(parquet_path),
        "manifest_path": str(manifest_path),
        "manifest_sha256": sha256_file(manifest_path),
        "rows": len(extracted),
        "pairs": len(pair_members),
        "label_counts": {str(key): value for key, value in sorted(label_counts.items())},
        "manipulation_counts": dict(sorted(manipulation_counts.items())),
        "dimensions": {"832x832": len(extracted)},
        "manipulated_masks": label_counts[1],
        "empty_manipulated_masks": 0,
        "mask_threshold": 128,
        "mean_true_edited_percent": float(
            np.mean(
                [
                    record["edited_percent"]
                    for record in extracted
                    if record["label"] == 1
                ]
            )
        ),
        "files": [
            {
                "sample_id": record["sample_id"],
                "source_id": record["source_id"],
                "label": record["label"],
                "image_path": project_path(record["image_path"]),
                "mask_path": (
                    project_path(record["mask_path"])
                    if record["mask_path"] is not None
                    else None
                ),
                "image_sha256": record["image_sha256"],
                "mask_sha256": record["mask_sha256"],
                "foreground_pixels": record["foreground_pixels"],
                "edited_percent": record["edited_percent"],
            }
            for record in extracted
        ],
    }
    audit_path.write_text(json.dumps(audit, indent=2), encoding="utf-8")
    print(json.dumps({key: value for key, value in audit.items() if key != "files"}, indent=2))
    print(f"COVERAGE manifest: {manifest_path}")
    print(f"COVERAGE audit: {audit_path}")


if __name__ == "__main__":
    main()
