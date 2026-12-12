"""Load the frozen TamperVision ensemble and classify one image."""

from __future__ import annotations

import json
from pathlib import Path
from typing import TypedDict

import numpy as np
import torch
from PIL import Image

from ai.models import build_classifier_from_checkpoint


class ClassificationResult(TypedDict):
    label: int
    label_name: str
    probability_manipulated: float
    probability_authentic: float
    threshold: float
    model_count: int


def build_model(checkpoint: dict[str, object]) -> torch.nn.Module:
    return build_classifier_from_checkpoint(checkpoint)  # type: ignore[arg-type]


class TamperVisionEnsemble:
    """Classify an image with the frozen, validation-selected ensemble."""

    def __init__(
        self,
        threshold_report: Path | str,
        *,
        device: str | torch.device | None = None,
    ) -> None:
        self.report_path = Path(threshold_report).resolve()
        self.report = json.loads(self.report_path.read_text(encoding="utf-8"))
        self.device = torch.device(
            device or ("cuda" if torch.cuda.is_available() else "cpu")
        )
        self.threshold = float(self.report["selected_threshold"])
        report_weights = [float(value) for value in self.report["weights"]]
        report_paths = [self._checkpoint_path(path) for path in self.report["checkpoints"]]
        active_members = [
            (path, weight)
            for path, weight in zip(report_paths, report_weights, strict=True)
            if weight > 0.0
        ]
        checkpoint_paths = [path for path, _ in active_members]
        self.weights = [weight for _, weight in active_members]
        if len(checkpoint_paths) != len(self.weights):
            raise ValueError("Checkpoint and ensemble-weight counts differ")
        if abs(sum(self.weights) - 1.0) > 1e-6:
            raise ValueError("Ensemble weights must sum to one")

        checkpoints = [
            torch.load(path, map_location=self.device, weights_only=False)
            for path in checkpoint_paths
        ]
        image_sizes = {
            int(checkpoint["configuration"]["image_size"])
            for checkpoint in checkpoints
        }
        if len(image_sizes) != 1:
            raise ValueError("Ensemble checkpoints use different image sizes")
        self.image_size = image_sizes.pop()
        self.models = [
            build_model(checkpoint).to(self.device).eval()
            for checkpoint in checkpoints
        ]

    def _checkpoint_path(self, reported_path: str) -> Path:
        """Use the training path when available, otherwise the bundled checkpoint."""

        original = Path(reported_path).expanduser()
        if original.is_file():
            return original.resolve()
        bundled = self.report_path.parent / original.name
        if bundled.is_file():
            return bundled.resolve()
        raise FileNotFoundError(
            f"Classifier checkpoint is unavailable: {original.name}"
        )

    def image_tensor(self, image_path: Path | str) -> torch.Tensor:
        path = Path(image_path).resolve()
        with Image.open(path) as image_file:
            image = image_file.convert("RGB").resize(
                (self.image_size, self.image_size),
                Image.Resampling.BILINEAR,
            )
            array = np.asarray(image, dtype=np.float32) / 255.0
        channel_first = np.ascontiguousarray(array.transpose(2, 0, 1))
        return torch.from_numpy(channel_first).unsqueeze(0).to(self.device)

    def predict(self, image_path: Path | str) -> ClassificationResult:
        image = self.image_tensor(image_path)
        with torch.no_grad():
            probability = sum(
                torch.sigmoid(model(image)).item() * weight
                for model, weight in zip(self.models, self.weights, strict=True)
            )
        label = int(probability >= self.threshold)
        return {
            "label": label,
            "label_name": "manipulated" if label else "authentic",
            "probability_manipulated": probability,
            "probability_authentic": 1.0 - probability,
            "threshold": self.threshold,
            "model_count": len(self.models),
        }
