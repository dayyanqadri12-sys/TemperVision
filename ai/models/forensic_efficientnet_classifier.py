"""EfficientNet classifier fused with a high-frequency forensic branch."""

from __future__ import annotations

import torch
from torch import nn
from torch.nn import functional as F
from torchvision.models import EfficientNet_B0_Weights, efficientnet_b0


def forensic_block(
    input_channels: int,
    output_channels: int,
    *,
    stride: int = 2,
) -> nn.Sequential:
    """Build a small residual-feature block for manipulation traces."""

    return nn.Sequential(
        nn.Conv2d(
            input_channels,
            output_channels,
            kernel_size=3,
            stride=stride,
            padding=1,
            bias=False,
        ),
        nn.BatchNorm2d(output_channels),
        nn.SiLU(inplace=True),
    )


class ForensicEfficientNetTamperClassifier(nn.Module):
    """Fuse RGB semantics with learned features from high-pass residuals.

    EfficientNet supplies the normal RGB representation. A much smaller branch
    receives ``image - local_average(image)`` and learns compression, boundary,
    and texture inconsistencies that are easily hidden in RGB content features.
    """

    def __init__(
        self,
        *,
        pretrained: bool = True,
        freeze_backbone: bool = True,
        unfreeze_last_blocks: int = 0,
    ) -> None:
        super().__init__()
        weights = EfficientNet_B0_Weights.DEFAULT if pretrained else None
        self.network = efficientnet_b0(weights=weights)
        final_layer = self.network.classifier[-1]
        if not isinstance(final_layer, nn.Linear):
            raise TypeError("Unexpected EfficientNet classifier structure")

        self.forensic_features = nn.Sequential(
            forensic_block(3, 16),
            forensic_block(16, 32),
            forensic_block(32, 48),
            forensic_block(48, 64),
        )
        self.forensic_pool = nn.AdaptiveAvgPool2d(1)
        self.network.classifier[-1] = nn.Linear(final_layer.in_features + 64, 1)

        feature_blocks = list(self.network.features.children())
        if unfreeze_last_blocks < 0 or unfreeze_last_blocks > len(feature_blocks):
            raise ValueError(
                "unfreeze_last_blocks must be between 0 and "
                f"{len(feature_blocks)}"
            )
        if not freeze_backbone and unfreeze_last_blocks:
            raise ValueError(
                "unfreeze_last_blocks is only used with a frozen backbone"
            )
        self.freeze_backbone = freeze_backbone
        self.unfreeze_last_blocks = unfreeze_last_blocks
        if self.freeze_backbone:
            for parameter in self.network.features.parameters():
                parameter.requires_grad = False
            if self.unfreeze_last_blocks:
                for block in feature_blocks[-self.unfreeze_last_blocks :]:
                    for parameter in block.parameters():
                        parameter.requires_grad = True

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

    def train(self, mode: bool = True) -> ForensicEfficientNetTamperClassifier:
        super().train(mode)
        if self.freeze_backbone:
            for block in self.network.features.children():
                if not any(parameter.requires_grad for parameter in block.parameters()):
                    block.eval()
        return self

    def forward(self, images: torch.Tensor) -> torch.Tensor:
        normalized_images = (images - self.image_mean) / self.image_std
        rgb_features = self.network.features(normalized_images)
        rgb_features = self.network.avgpool(rgb_features)
        rgb_features = torch.flatten(rgb_features, 1)
        rgb_features = self.network.classifier[0](rgb_features)

        blurred = F.avg_pool2d(images, kernel_size=5, stride=1, padding=2)
        residual = (images - blurred) * 5.0
        forensic_features = self.forensic_features(residual)
        forensic_features = self.forensic_pool(forensic_features).flatten(1)

        fused_features = torch.cat((rgb_features, forensic_features), dim=1)
        return self.network.classifier[-1](fused_features).squeeze(1)
