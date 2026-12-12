"""MobileNet U-Net with a lightweight high-frequency forensic branch."""

from __future__ import annotations

import torch
from torch import nn
from torch.nn import functional as F

from .mobilenet_segmenter import MobileNetTamperSegmenter


def forensic_block(input_channels: int, output_channels: int) -> nn.Sequential:
    return nn.Sequential(
        nn.Conv2d(
            input_channels,
            output_channels,
            kernel_size=3,
            stride=2,
            padding=1,
            bias=False,
        ),
        nn.BatchNorm2d(output_channels),
        nn.ReLU(inplace=True),
    )


class ForensicMobileNetTamperSegmenter(MobileNetTamperSegmenter):
    """Fuse RGB semantics with a learned branch fed by high-pass residuals."""

    def __init__(
        self,
        *,
        pretrained: bool = True,
        freeze_encoder: bool = True,
        unfreeze_last_blocks: int = 0,
        input_mode: str = "rgb",
    ) -> None:
        super().__init__(
            pretrained=pretrained,
            freeze_encoder=freeze_encoder,
            unfreeze_last_blocks=unfreeze_last_blocks,
            input_mode=input_mode,
        )
        self.forensic_blocks = nn.ModuleList(
            [
                forensic_block(3, 16),
                forensic_block(16, 16),
                forensic_block(16, 24),
                forensic_block(24, 48),
            ]
        )

    def forward(self, images: torch.Tensor) -> torch.Tensor:
        blurred = F.avg_pool2d(images, kernel_size=5, stride=1, padding=2)
        residual = (images - blurred) * 5.0
        forensic_features: list[torch.Tensor] = []
        for block in self.forensic_blocks:
            residual = block(residual)
            forensic_features.append(residual)

        outputs = (images - self.image_mean) / self.image_std
        skips: dict[int, torch.Tensor] = {}
        feature_to_forensic = {0: 0, 1: 1, 3: 2, 8: 3}
        for index, block in enumerate(self.features):
            outputs = block(outputs)
            forensic_index = feature_to_forensic.get(index)
            if forensic_index is not None:
                skips[index] = outputs + forensic_features[forensic_index]
        outputs = self.decoder4(outputs, skips[8])
        outputs = self.decoder3(outputs, skips[3])
        outputs = self.decoder2(outputs, skips[1])
        outputs = self.decoder1(outputs, skips[0])
        outputs = self.final_convolutions(self.final_up(outputs))
        return self.output(outputs)
