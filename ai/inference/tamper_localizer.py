"""Pixel-level tamper localization and heatmap artifact generation."""

from __future__ import annotations

import json
from pathlib import Path
from typing import TypedDict

import cv2
import numpy as np
import torch
from PIL import Image

from ai.models import (
    ForensicMobileNetTamperSegmenter,
    MobileNetTamperSegmenter,
    TamperUNet,
)


class LocalizationResult(TypedDict):
    edited_percent: float
    threshold: float
    checkpoint_epoch: int
    image_width: int
    image_height: int
    mask_path: str
    heatmap_path: str
    overlay_path: str


def build_segmenter(checkpoint: dict[str, object]) -> torch.nn.Module:
    """Rebuild the correct segmentation architecture for one checkpoint."""

    configuration = checkpoint.get("configuration")
    if not isinstance(configuration, dict):
        raise ValueError("Segmentation checkpoint configuration is invalid")
    model_name = checkpoint.get("model_name")
    if model_name == "MobileNetTamperSegmenter":
        model = MobileNetTamperSegmenter(
            pretrained=False,
            freeze_encoder=True,
            input_mode=str(configuration.get("input_mode", "rgb")),
        )
    elif model_name == "ForensicMobileNetTamperSegmenter":
        model = ForensicMobileNetTamperSegmenter(
            pretrained=False,
            freeze_encoder=True,
            input_mode=str(configuration.get("input_mode", "rgb")),
        )
    elif model_name == "TamperUNet":
        model = TamperUNet(base_channels=int(configuration.get("base_channels", 16)))
    else:
        raise ValueError(f"Unsupported segmentation checkpoint model: {model_name}")
    model.load_state_dict(checkpoint["model_state_dict"])  # type: ignore[arg-type]
    return model


class TamperLocalizer:
    """Predict a tamper mask and render human-readable heatmap files."""

    def __init__(
        self,
        threshold_report: Path | str,
        *,
        device: str | torch.device | None = None,
    ) -> None:
        self.report_path = Path(threshold_report).resolve()
        self.report = json.loads(self.report_path.read_text(encoding="utf-8"))
        reported_checkpoint = Path(self.report["checkpoint"]).expanduser()
        if reported_checkpoint.is_file():
            self.checkpoint_path = reported_checkpoint.resolve()
        else:
            self.checkpoint_path = (
                self.report_path.parent / reported_checkpoint.name
            ).resolve()
        if not self.checkpoint_path.is_file():
            raise FileNotFoundError(
                f"Localizer checkpoint is unavailable: {reported_checkpoint.name}"
            )
        self.device = torch.device(
            device or ("cuda" if torch.cuda.is_available() else "cpu")
        )
        checkpoint = torch.load(
            self.checkpoint_path,
            map_location=self.device,
            weights_only=False,
        )
        configuration = checkpoint.get("configuration")
        if not isinstance(configuration, dict):
            raise ValueError("Segmentation checkpoint configuration is invalid")
        self.image_size = int(configuration["image_size"])
        self.threshold = float(self.report["selected_threshold"])
        self.checkpoint_epoch = int(checkpoint["epoch"])
        self.model = build_segmenter(checkpoint).to(self.device).eval()

    def _load_image(self, image_path: Path | str) -> tuple[np.ndarray, torch.Tensor]:
        path = Path(image_path).resolve()
        if not path.is_file():
            raise FileNotFoundError(f"Image does not exist: {path}")
        with Image.open(path) as image_file:
            original = np.asarray(image_file.convert("RGB"), dtype=np.uint8)
            resized = image_file.convert("RGB").resize(
                (self.image_size, self.image_size),
                Image.Resampling.BILINEAR,
            )
            resized_array = np.asarray(resized, dtype=np.float32) / 255.0
        channel_first = np.ascontiguousarray(resized_array.transpose(2, 0, 1))
        tensor = torch.from_numpy(channel_first).unsqueeze(0).to(self.device)
        return original, tensor

    def probability_map(self, image_path: Path | str) -> tuple[np.ndarray, np.ndarray]:
        """Return the original RGB image and an original-size probability map."""

        original, tensor = self._load_image(image_path)
        with torch.no_grad():
            probability = torch.sigmoid(self.model(tensor))[0, 0].cpu().numpy()
        height, width = original.shape[:2]
        full_size_probability = cv2.resize(
            probability,
            (width, height),
            interpolation=cv2.INTER_LINEAR,
        )
        return original, np.clip(full_size_probability, 0.0, 1.0)

    def predict(
        self,
        image_path: Path | str,
        output_directory: Path | str,
        *,
        overlay_alpha: float = 0.55,
    ) -> LocalizationResult:
        """Save a binary mask, masked heatmap, and overlay for one image."""

        if not 0.0 <= overlay_alpha <= 1.0:
            raise ValueError("overlay_alpha must be between 0 and 1")
        output = Path(output_directory).resolve()
        output.mkdir(parents=True, exist_ok=True)
        original, probabilities = self.probability_map(image_path)
        binary = probabilities >= self.threshold
        edited_percent = float(binary.mean() * 100.0)

        mask = (binary.astype(np.uint8) * 255)
        probability_bytes = np.rint(probabilities * 255.0).astype(np.uint8)
        heatmap_bgr = cv2.applyColorMap(probability_bytes, cv2.COLORMAP_JET)
        heatmap_rgb = cv2.cvtColor(heatmap_bgr, cv2.COLOR_BGR2RGB)
        masked_heatmap = np.zeros_like(heatmap_rgb)
        masked_heatmap[binary] = heatmap_rgb[binary]
        overlay = original.copy().astype(np.float32)
        overlay[binary] = (
            (1.0 - overlay_alpha) * overlay[binary]
            + overlay_alpha * heatmap_rgb[binary].astype(np.float32)
        )
        overlay = np.clip(overlay, 0, 255).astype(np.uint8)

        mask_path = output / "mask.png"
        heatmap_path = output / "heatmap.png"
        overlay_path = output / "overlay.png"
        Image.fromarray(mask, mode="L").save(mask_path)
        Image.fromarray(masked_heatmap, mode="RGB").save(heatmap_path)
        Image.fromarray(overlay, mode="RGB").save(overlay_path)
        height, width = original.shape[:2]
        return {
            "edited_percent": edited_percent,
            "threshold": self.threshold,
            "checkpoint_epoch": self.checkpoint_epoch,
            "image_width": width,
            "image_height": height,
            "mask_path": str(mask_path),
            "heatmap_path": str(heatmap_path),
            "overlay_path": str(overlay_path),
        }
