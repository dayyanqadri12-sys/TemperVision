"""Construct classifier models from saved TamperVision checkpoints."""

from __future__ import annotations

from typing import Any

from torch import nn

from .efficientnet_classifier import EfficientNetTamperClassifier
from .forensic_efficientnet_classifier import ForensicEfficientNetTamperClassifier
from .mobilenet_classifier import MobileNetTamperClassifier
from .simple_cnn import SimpleTamperClassifier


def build_classifier_from_checkpoint(
    checkpoint: dict[str, Any],
    *,
    load_weights: bool = True,
) -> nn.Module:
    """Recreate the exact classifier architecture recorded in a checkpoint."""

    configuration = checkpoint.get("configuration")
    if not isinstance(configuration, dict):
        raise ValueError("Checkpoint configuration is invalid")
    model_name = checkpoint.get("model_name")
    common_options = {
        "pretrained": False,
        "freeze_backbone": not configuration.get("fine_tune_backbone", False),
        "unfreeze_last_blocks": int(configuration.get("unfreeze_last_blocks", 0)),
    }
    if model_name == "MobileNetTamperClassifier":
        model: nn.Module = MobileNetTamperClassifier(**common_options)
    elif model_name == "EfficientNetTamperClassifier":
        model = EfficientNetTamperClassifier(**common_options)
    elif model_name == "ForensicEfficientNetTamperClassifier":
        model = ForensicEfficientNetTamperClassifier(**common_options)
    elif model_name == "SimpleTamperClassifier":
        model = SimpleTamperClassifier()
    else:
        raise ValueError(f"Unsupported checkpoint model: {model_name}")
    if load_weights:
        model.load_state_dict(checkpoint["model_state_dict"])
    return model
