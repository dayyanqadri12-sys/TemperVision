"""A MobileNetV3-Small encoder with a U-Net-style localization decoder."""

from __future__ import annotations

import torch
from torch import nn
from torch.nn import functional as F
from torchvision.models import MobileNet_V3_Small_Weights, mobilenet_v3_small

from .tamper_unet import DoubleConv, UpBlock


class MobileNetTamperSegmenter(nn.Module):
    """Produce a tamper logit map using pretrained multi-scale features."""

    def __init__(
        self,
        *,
        pretrained: bool = True,
        freeze_encoder: bool = True,
        unfreeze_last_blocks: int = 0,
        input_mode: str = "rgb",
    ) -> None:
        super().__init__()
        if unfreeze_last_blocks < 0:
            raise ValueError("unfreeze_last_blocks cannot be negative")
        if input_mode not in {"rgb", "residual"}:
            raise ValueError("input_mode must be 'rgb' or 'residual'")
        weights = MobileNet_V3_Small_Weights.DEFAULT if pretrained else None
        network = mobilenet_v3_small(weights=weights)
        self.features = network.features
        self.freeze_encoder = freeze_encoder
        self.unfreeze_last_blocks = min(unfreeze_last_blocks, len(self.features))
        self.input_mode = input_mode
        if freeze_encoder:
            for parameter in self.features.parameters():
                parameter.requires_grad = False
            if self.unfreeze_last_blocks:
                for block in self.features[-self.unfreeze_last_blocks :]:
                    for parameter in block.parameters():
                        parameter.requires_grad = True

        self.decoder4 = UpBlock(576, 48, 96)
        self.decoder3 = UpBlock(96, 24, 48)
        self.decoder2 = UpBlock(48, 16, 24)
        self.decoder1 = UpBlock(24, 16, 16)
        self.final_up = nn.ConvTranspose2d(16, 8, kernel_size=2, stride=2)
        self.final_convolutions = DoubleConv(8, 8)
        self.output = nn.Conv2d(8, 1, kernel_size=1)
        self.register_buffer(
            "image_mean",
            torch.tensor([0.485, 0.456, 0.406]).view(1, 3, 1, 1),
            persistent=False,
        )
        self.register_buffer(
            "image_std",
            torch.tensor([0.229, 0.224, 0.225]).view(1, 3, 1, 1),
            persistent=False,
        )

    def train(self, mode: bool = True) -> MobileNetTamperSegmenter:
        super().train(mode)
        if self.freeze_encoder:
            if self.unfreeze_last_blocks:
                for block in self.features[: -self.unfreeze_last_blocks]:
                    block.eval()
            else:
                self.features.eval()
        return self

    def forward(self, images: torch.Tensor) -> torch.Tensor:
        encoder_images = images
        if self.input_mode == "residual":
            blurred = F.avg_pool2d(images, kernel_size=5, stride=1, padding=2)
            encoder_images = ((images - blurred) * 5.0 + 0.5).clamp(0.0, 1.0)
        outputs = (encoder_images - self.image_mean) / self.image_std
        skips: dict[int, torch.Tensor] = {}
        for index, block in enumerate(self.features):
            outputs = block(outputs)
            if index in {0, 1, 3, 8}:
                skips[index] = outputs
        outputs = self.decoder4(outputs, skips[8])
        outputs = self.decoder3(outputs, skips[3])
        outputs = self.decoder2(outputs, skips[1])
        outputs = self.decoder1(outputs, skips[0])
        outputs = self.final_convolutions(self.final_up(outputs))
        return self.output(outputs)
