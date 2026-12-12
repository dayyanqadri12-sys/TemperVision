"""Extract, audit, and group-split the packaged CASIAv1 benchmark."""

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

DEFAULT_PACKAGE_ROOT = (
    PROJECT_ROOT / "dataset" / "external" / "casiav1" / "package"
)
DEFAULT_OUTPUT_ROOT = PROJECT_ROOT / "dataset" / "external" / "casiav1"
DEFAULT_SPLIT_ROOT = PROJECT_ROOT / "dataset" / "splits" / "casiav1_v1"
EXPECTED_SHARD_SIZES = [
    267627482,
    267997928,
    267604947,
    268148470,
    268343295,
    130057647,
]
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
SOURCE_TOKEN = re.compile(r"[a-z]{3}\d{4}")


class DisjointSet:
    def __init__(self) -> None:
        self.parent: dict[str, str] = {}

    def find(self, value: str) -> str:
        self.parent.setdefault(value, value)
        if self.parent[value] != value:
            self.parent[value] = self.find(self.parent[value])
        return self.parent[value]

    def union(self, first: str, second: str) -> None:
        first_root = self.find(first)
        second_root = self.find(second)
        if first_root != second_root:
            self.parent[max(first_root, second_root)] = min(first_root, second_root)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package-root", type=Path, default=DEFAULT_PACKAGE_ROOT)
    parser.add_argument("--output-root", type=Path, default=DEFAULT_OUTPUT_ROOT)
    parser.add_argument("--split-root", type=Path, default=DEFAULT_SPLIT_ROOT)
    parser.add_argument("--validation-fraction", type=float, default=0.20)
    parser.add_argument("--seed", type=int, default=20261205)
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


def source_tokens(source_id: str) -> list[str]:
    compact = re.sub(r"[^a-z0-9]", "", source_id.lower())
    return sorted(set(SOURCE_TOKEN.findall(compact)))


def validation_group_ids(
    rows: list[dict[str, Any]],
    validation_fraction: float,
    seed: int,
) -> set[str]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        grouped[row["group_id"]].append(row)
    group_names = sorted(grouped)
    random.Random(seed).shuffle(group_names)
    targets = {
        label: round(sum(row["label"] == label for row in rows) * validation_fraction)
        for label in (0, 1)
    }

    def score(counts: Counter[int]) -> float:
        return sum(
            abs(counts[label] - targets[label]) / max(targets[label], 1)
            for label in (0, 1)
        )

    selected: set[str] = set()
    counts: Counter[int] = Counter()
    for group_name in group_names:
        candidate = counts.copy()
        candidate.update(row["label"] for row in grouped[group_name])
        if score(candidate) <= score(counts):
            selected.add(group_name)
            counts = candidate
    if not selected:
        selected.add(group_names[0])
    return selected


def main() -> None:
    args = parse_args()
    package_root = args.package_root.resolve()
    output_root = args.output_root.resolve()
    split_root = args.split_root.resolve()
    shard_root = package_root / "casiav1" / "parquet"
    shards = sorted(shard_root.glob("test-*-of-00006.parquet"))
    if len(shards) != 6:
        raise FileNotFoundError(f"Expected six CASIAv1 shards under {shard_root}")
    sizes = [path.stat().st_size for path in shards]
    if sizes != EXPECTED_SHARD_SIZES:
        raise ValueError(f"CASIAv1 shard sizes do not match: {sizes}")
    for destination in (output_root, split_root):
        try:
            destination.relative_to(PROJECT_ROOT)
        except ValueError as error:
            raise ValueError("Output paths must stay inside TamperVision") from error

    image_root = output_root / "images"
    mask_root = output_root / "masks"
    (image_root / "authentic").mkdir(parents=True, exist_ok=True)
    (image_root / "manipulated").mkdir(parents=True, exist_ok=True)
    (mask_root / "manipulated").mkdir(parents=True, exist_ok=True)
    rows: list[dict[str, Any]] = []
    label_counts: Counter[int] = Counter()
    manipulation_counts: Counter[str] = Counter()
    disjoint_set = DisjointSet()

    for shard in shards:
        parquet_file = parquet.ParquetFile(shard)
        missing = EXPECTED_COLUMNS - set(parquet_file.schema_arrow.names)
        if missing:
            raise ValueError(f"{shard.name} is missing columns: {sorted(missing)}")
        for batch in parquet_file.iter_batches(batch_size=8):
            for record in batch.to_pylist():
                sample_id = str(record["sample_id"])
                source_id = str(record["filename_source_id"])
                label = int(record["label"])
                if label not in {0, 1}:
                    raise ValueError(f"{sample_id}: unsupported label {label}")
                tokens = source_tokens(source_id)
                if not tokens:
                    tokens = ["sample-" + hashlib.sha256(sample_id.encode()).hexdigest()]
                for token in tokens[1:]:
                    disjoint_set.union(tokens[0], token)
                image_bytes = embedded_bytes(record["image"], "image", sample_id)
                with Image.open(BytesIO(image_bytes)) as image_file:
                    image_file.load()
                    image_size = image_file.size
                    image_format = image_file.format
                declared_size = (int(record["width"]), int(record["height"]))
                if image_format != "PNG" or image_size != declared_size:
                    raise ValueError(f"{sample_id}: invalid image format or dimensions")
                output_name = hashlib.sha256(sample_id.encode()).hexdigest()[:20] + ".png"
                label_name = "manipulated" if label else "authentic"
                image_path = image_root / label_name / output_name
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
                            raise ValueError(f"{sample_id}: image and mask sizes differ")
                        mask_array = np.asarray(mask, dtype=np.uint8)
                    foreground_pixels = int((mask_array >= 128).sum())
                    if foreground_pixels == 0:
                        raise ValueError(f"{sample_id}: manipulated mask is empty")
                    mask_path = mask_root / "manipulated" / output_name
                    mask_path.write_bytes(mask_bytes)
                    mask_sha256 = sha256_bytes(mask_bytes)
                elif record["has_mask"] or record["mask"] is not None:
                    raise ValueError(f"{sample_id}: authentic row unexpectedly has a mask")
                label_counts[label] += 1
                manipulation_counts[str(record["manipulation"])] += 1
                rows.append(
                    {
                        "tokens": tokens,
                        "source_sample_id": sample_id,
                        "sample_id": "casiav1-" + hashlib.sha256(
                            sample_id.encode()
                        ).hexdigest()[:16],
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

    if label_counts != Counter({0: 800, 1: 920}):
        raise ValueError(f"Unexpected CASIAv1 class counts: {label_counts}")
    for row in rows:
        component_tokens = sorted(
            {disjoint_set.find(token) for token in row["tokens"]}
        )
        row["group_id"] = "casiav1-" + hashlib.sha256(
            "|".join(component_tokens).encode()
        ).hexdigest()[:16]
    validation_groups = validation_group_ids(rows, args.validation_fraction, args.seed)
    for row in rows:
        row["split"] = (
            "validation" if row["group_id"] in validation_groups else "train"
        )

    train_tokens = {
        token
        for row in rows
        if row["split"] == "train"
        for token in row["tokens"]
    }
    validation_tokens = {
        token
        for row in rows
        if row["split"] == "validation"
        for token in row["tokens"]
    }
    token_overlap = train_tokens & validation_tokens
    if token_overlap:
        raise ValueError(f"CASIA source-token leakage: {sorted(token_overlap)[:10]}")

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
                {field: row[field] for field in fieldnames} for row in split_rows
            )

    split_counts = Counter((row["split"], row["label"]) for row in rows)
    audit = {
        "status": "passed",
        "dataset": "CASIAv1",
        "purpose": "additional training and validation data; never final test data",
        "packaged_source": "https://huggingface.co/datasets/ThaneJoss/CASIAv1",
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
        "source_token_overlap": 0,
        "empty_manipulated_masks": 0,
        "mask_threshold": 128,
        "shards": [
            {
                "path": str(path),
                "bytes": path.stat().st_size,
                "sha256": sha256_file(path),
            }
            for path in shards
        ],
        "train_csv": str(split_root / "train.csv"),
        "train_csv_sha256": sha256_file(split_root / "train.csv"),
        "validation_csv": str(split_root / "validation.csv"),
        "validation_csv_sha256": sha256_file(split_root / "validation.csv"),
        "files": rows,
    }
    audit_path = output_root / "casiav1_audit.json"
    audit_path.write_text(json.dumps(audit, indent=2), encoding="utf-8")
    print(json.dumps({key: value for key, value in audit.items() if key != "files"}, indent=2))
    print(f"CASIAv1 audit: {audit_path}")


if __name__ == "__main__":
    main()
