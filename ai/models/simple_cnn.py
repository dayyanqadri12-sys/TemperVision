"""A small learning-focused CNN for authentic/manipulated classification."""

from __future__ import annotations

import torch
from torch import nn


def convolution_block(input_channels: int, output_channels: int) -> nn.Sequential:
    """Reduce width and height by half while learning visual features."""

    return nn.Sequential(
        nn.Conv2d(
            input_channels,
            output_channels,
            kernel_size=3,
            padding=1,
            bias=False,
        ),
        nn.BatchNorm2d(output_channels),
        nn.ReLU(inplace=True),
        nn.MaxPool2d(kernel_size=2),
    )


class SimpleTamperClassifier(nn.Module):
    """Classify an RGB image as authentic or manipulated.

    The model returns one raw value (a logit) per image. During training that
    logit should be passed directly to ``BCEWithLogitsLoss``. For display or
    inference, ``torch.sigmoid(logit)`` converts it into a 0..1 probability.
    """

    def __init__(self, dropout_probability: float = 0.30) -> None:
        super().__init__()

        if not 0.0 <= dropout_probability < 1.0:
            raise ValueError("dropout_probability must be between 0 and 1")

        self.features = nn.Sequential(
            convolution_block(3, 16),
            convolution_block(16, 32),
            convolution_block(32, 64),
            convolution_block(64, 128),
        )
        self.global_pool = nn.AdaptiveAvgPool2d((1, 1))
        self.classifier = nn.Sequential(
            nn.Flatten(),
            nn.Dropout(p=dropout_probability),
            nn.Linear(128, 1),
        )

    def forward(self, images: torch.Tensor) -> torch.Tensor:
        """Return one manipulation logit for every image in the batch."""

        features = self.features(images)
        pooled_features = self.global_pool(features)
        logits = self.classifier(pooled_features)
        return logits.squeeze(1)
