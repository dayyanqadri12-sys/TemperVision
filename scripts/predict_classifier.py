"""Classify one image with the frozen TamperVision ensemble."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ai.inference import TamperVisionEnsemble  # noqa: E402


DEFAULT_REPORT = (
    PROJECT_ROOT
    / "outputs"
    / "checkpoints"
    / "cycle2_cross_arch_ensemble_final"
    / "threshold_analysis_constrained.json"
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", type=Path, required=True)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    classifier = TamperVisionEnsemble(args.report)
    result = classifier.predict(args.image)
    print(json.dumps({"image": str(args.image.resolve()), **result}, indent=2))


if __name__ == "__main__":
    main()
