"""A transfer-learning classifier built on pretrained MobileNetV3-Small."""

from __future__ import annotations

import torch
from torch import nn
from torchvision.models import MobileNet_V3_Small_Weights, mobilenet_v3_small


class MobileNetTamperClassifier(nn.Module):
    """Classify authentic/manipulated images using pretrained visual features."""

    def __init__(
        self,
        *,
        pretrained: bool = True,
        freeze_backbone: bool = True,
        unfreeze_last_blocks: int = 0,
    ) -> None:
        super().__init__()

        weights = MobileNet_V3_Small_Weights.DEFAULT if pretrained else None
        self.network = mobilenet_v3_small(weights=weights)
        final_layer = self.network.classifier[-1]
        if not isinstance(final_layer, nn.Linear):
            raise TypeError("Unexpected MobileNetV3 classifier structure")
        self.network.classifier[-1] = nn.Linear(final_layer.in_features, 1)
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

    def train(self, mode: bool = True) -> MobileNetTamperClassifier:
        """Keep the frozen feature extractor in evaluation mode."""

        super().train(mode)
        if self.freeze_backbone:
            for block in self.network.features.children():
                if not any(parameter.requires_grad for parameter in block.parameters()):
                    block.eval()
        return self

    def forward(self, images: torch.Tensor) -> torch.Tensor:
        normalized_images = (images - self.image_mean) / self.image_std
        logits = self.network(normalized_images)
        return logits.squeeze(1)
