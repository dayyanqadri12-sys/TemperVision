"""Fully verify, safely extract, and audit IMD2020 authentic-image archives."""

from __future__ import annotations

import argparse
import json
import zipfile
from pathlib import Path, PurePosixPath

from PIL import Image


EXPECTED_ARCHIVES = {
    "IMD2020_real_01.zip": 1_960_999_112,
    "IMD2020_real_02.zip": 1_826_095_143,
    "IMD2020_real_03.zip": 2_012_552_984,
    "IMD2020_real_04.zip": 1_446_316_505,
}
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png"}


def write_json(path: Path, payload: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(f"{path.suffix}.tmp")
    temporary.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    temporary.replace(path)


def safe_member_path(member_name: str) -> PurePosixPath:
    normalized = PurePosixPath(member_name.replace("\\", "/"))
    if normalized.is_absolute() or ".." in normalized.parts:
        raise ValueError(f"Unsafe ZIP member path: {member_name}")
    return normalized


def verify_and_extract_archive(
    archive_path: Path,
    extract_directory: Path,
) -> dict[str, object]:
    expected_size = EXPECTED_ARCHIVES[archive_path.name]
    actual_size = archive_path.stat().st_size
    if actual_size != expected_size:
        raise ValueError(
            f"Size mismatch for {archive_path.name}: "
            f"expected {expected_size}, received {actual_size}"
        )

    with zipfile.ZipFile(archive_path) as archive:
        members = archive.infolist()
        for member in members:
            safe_member_path(member.filename)

        bad_member = archive.testzip()
        if bad_member is not None:
            raise ValueError(
                f"CRC verification failed in {archive_path.name}: {bad_member}"
            )

        extract_directory.mkdir(parents=True, exist_ok=True)
        archive.extractall(extract_directory)

    image_count = sum(
        1
        for path in extract_directory.rglob("*")
        if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS
    )
    return {
        "archive": archive_path.name,
        "archive_bytes": actual_size,
        "zip_entries": len(members),
        "extracted_images": image_count,
        "crc_valid": True,
    }


def audit_extracted_images(extract_root: Path) -> dict[str, object]:
    image_paths = sorted(
        path
        for path in extract_root.rglob("*")
        if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS
    )
    corrupt_images: list[str] = []

    for image_path in image_paths:
        try:
            with Image.open(image_path) as image:
                image.verify()
        except Exception as error:
            corrupt_images.append(f"{image_path}: {error}")

    return {
        "image_count": len(image_paths),
        "corrupt_image_count": len(corrupt_images),
        "corrupt_images": corrupt_images,
        "expected_image_count": 35_000,
        "expected_count_matches": len(image_paths) == 35_000,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archives-dir", type=Path, required=True)
    parser.add_argument("--extract-dir", type=Path, required=True)
    parser.add_argument("--status", type=Path, required=True)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    archives_directory = args.archives_dir.resolve()
    extract_root = args.extract_dir.resolve()
    status_path = args.status.resolve()

    try:
        archive_results: list[dict[str, object]] = []
        for index, archive_name in enumerate(EXPECTED_ARCHIVES, start=1):
            write_json(
                status_path,
                {
                    "state": "VerifyingAndExtracting",
                    "current_archive": archive_name,
                    "archive_number": index,
                    "archive_total": len(EXPECTED_ARCHIVES),
                    "message": "Running full CRC verification before extraction.",
                },
            )
            part_name = f"part_{index:02d}"
            result = verify_and_extract_archive(
                archives_directory / archive_name,
                extract_root / part_name,
            )
            archive_results.append(result)

        write_json(
            status_path,
            {
                "state": "Auditing",
                "message": "Verifying all extracted images with Pillow.",
                "archives": archive_results,
            },
        )
        audit = audit_extracted_images(extract_root)
        report = {
            "state": "Completed",
            "message": "Archives passed CRC, extraction, and image audit.",
            "archives": archive_results,
            "audit": audit,
        }
        write_json(status_path, report)
        print(json.dumps(report, indent=2))

        if audit["corrupt_image_count"]:
            raise SystemExit(1)
    except Exception as error:
        write_json(
            status_path,
            {
                "state": "Failed",
                "message": str(error),
            },
        )
        raise


if __name__ == "__main__":
    main()
