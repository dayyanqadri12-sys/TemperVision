"""Classify and localize image manipulation, then save visual evidence."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ai.inference import TamperLocalizer, TamperVisionEnsemble  # noqa: E402


DEFAULT_CLASSIFIER_REPORT = (
    PROJECT_ROOT
    / "outputs"
    / "checkpoints"
    / "cycle2_cross_arch_ensemble_final"
    / "threshold_analysis_constrained.json"
)
DEFAULT_LOCALIZER_REPORT = (
    PROJECT_ROOT
    / "outputs"
    / "checkpoints"
    / "segmenter_forensic_highres256"
    / "threshold_analysis.json"
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--classifier-report", type=Path, default=DEFAULT_CLASSIFIER_REPORT)
    parser.add_argument("--localizer-report", type=Path, default=DEFAULT_LOCALIZER_REPORT)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    image_path = args.image.resolve()
    output_directory = (
        args.output_dir.resolve()
        if args.output_dir
        else PROJECT_ROOT / "outputs" / "predictions" / f"{image_path.stem}_analysis"
    )
    classifier = TamperVisionEnsemble(args.classifier_report)
    localizer = TamperLocalizer(args.localizer_report)
    classification = classifier.predict(image_path)
    localization = localizer.predict(image_path, output_directory)
    report = {
        "image": str(image_path),
        "classification": classification,
        "localization": localization,
        "interpretation": (
            "The classifier predicts manipulation; the heatmap shows candidate edited pixels."
            if classification["label"] == 1
            else "The classifier predicts authentic; localization artifacts are retained for review."
        ),
    }
    report_path = output_directory / "report.json"
    report["report_path"] = str(report_path)
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
