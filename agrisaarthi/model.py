"""The disease models and their image preprocessing.

Every model starts from weights learned on millions of photos and gets a new final layer for our 16 answers.
"""
import torch
from torch import nn
from torchvision import models, transforms

from .config import CONFIG, path

MEAN, STD = [0.485, 0.456, 0.406], [0.229, 0.224, 0.225]  # ImageNet values, also used by DINOv2

# Each model with the photo size it was designed for, the name of its new final layer, and how big the learning
# steps of its pretrained part are compared with that new layer. A pretrained transformer needs much smaller
# steps, or it forgets what it learned (standard fine-tuning practice).
ARCHS = {
    "efficientnet_b3": {"size": 300, "head": "classifier.", "body_lr": 1.0},
    "mobilenet_v3_large": {"size": 300, "head": "classifier.3.", "body_lr": 1.0},
    "resnet50": {"size": 300, "head": "fc.", "body_lr": 1.0},
    "convnext_tiny": {"size": 224, "head": "classifier.2.", "body_lr": 0.33},
    "dinov2_small": {"size": 224, "head": "head.", "body_lr": 0.1},
}


def eval_transform(size):
    """Used for validation, testing and the app."""
    return transforms.Compose([transforms.Resize((size, size)), transforms.ToTensor(), transforms.Normalize(MEAN, STD)])


def get_device():
    if torch.cuda.is_available():
        return "cuda"
    return "mps" if torch.backends.mps.is_available() else "cpu"


class DinoV2(nn.Module):
    """DINOv2-Small (Meta, Apache 2.0 licence): a vision transformer that learned from 142 million photos without
    labels. It cuts a 224 px photo into 16 x 16 patches of 14 px. Our final layer reads its summary token and the
    average of its 256 patch tokens."""

    def __init__(self, num_classes, pretrained):
        super().__init__()
        from transformers import Dinov2Config, Dinov2Model
        if pretrained:
            self.body = Dinov2Model.from_pretrained("facebook/dinov2-small", drop_path_rate=0.1)
        else:  # the same shape, without downloading anything (the trained weights come from our checkpoint)
            self.body = Dinov2Model(Dinov2Config(hidden_size=384, num_attention_heads=6, num_hidden_layers=12,
                                                 patch_size=14, image_size=518))
        width = self.body.config.hidden_size
        self.head = nn.Sequential(nn.Dropout(CONFIG["model"]["dropout"]), nn.Linear(2 * width, num_classes))

    def forward(self, x):
        tokens = self.body(pixel_values=x).last_hidden_state
        return self.head(torch.cat([tokens[:, 0], tokens[:, 1:].mean(1)], 1))


def build_model(num_classes, pretrained, arch="efficientnet_b3"):
    """The chosen model with a new final layer for our classes."""
    if arch == "efficientnet_b3":
        model = models.efficientnet_b3(weights=models.EfficientNet_B3_Weights.IMAGENET1K_V1 if pretrained else None)
        model.classifier = nn.Sequential(nn.Dropout(CONFIG["model"]["dropout"]),
                                         nn.Linear(model.classifier[1].in_features, num_classes))
    elif arch == "mobilenet_v3_large":
        model = models.mobilenet_v3_large(weights=models.MobileNet_V3_Large_Weights.IMAGENET1K_V2 if pretrained else None)
        model.classifier[-1] = nn.Linear(model.classifier[-1].in_features, num_classes)
    elif arch == "resnet50":
        model = models.resnet50(weights=models.ResNet50_Weights.IMAGENET1K_V2 if pretrained else None)
        model.fc = nn.Sequential(nn.Dropout(CONFIG["model"]["dropout"]), nn.Linear(model.fc.in_features, num_classes))
    elif arch == "convnext_tiny":
        model = models.convnext_tiny(weights=models.ConvNeXt_Tiny_Weights.IMAGENET1K_V1 if pretrained else None)
        model.classifier[2] = nn.Linear(model.classifier[2].in_features, num_classes)
    elif arch == "dinov2_small":
        model = DinoV2(num_classes, pretrained)
    else:
        raise ValueError(arch)
    return model


def parameter_groups(model, arch, learning_rate):
    """The new final layer learns at the full rate, the pretrained part at ARCHS[arch]["body_lr"] times it."""
    head = [p for name, p in model.named_parameters() if name.startswith(ARCHS[arch]["head"])]
    body = [p for name, p in model.named_parameters() if not name.startswith(ARCHS[arch]["head"])]
    assert head and body, f"final layer {ARCHS[arch]['head']} not found"
    return [{"params": head, "lr": learning_rate}, {"params": body, "lr": learning_rate * ARCHS[arch]["body_lr"]}]


def load_trained_model(device="cpu", checkpoint=CONFIG["model"]["checkpoint"]):
    """Return (model, class names, extras) from a saved checkpoint. Extras hold the temperature, threshold and
    the photo size of the model."""
    saved = torch.load(path(checkpoint), map_location=device, weights_only=True)
    arch = saved.get("arch", "efficientnet_b3")
    model = build_model(len(saved["classes"]), pretrained=False, arch=arch)
    model.load_state_dict(saved["model"])
    extras = {"temperature": saved.get("temperature", 1.0), "threshold": saved.get("threshold"), "arch": arch,
              "size": ARCHS[arch]["size"]}
    return model.to(device).eval(), saved["classes"], extras


def publish(source, target):
    """Copy a trained checkpoint for the app with its weights in 16-bit numbers: half the size (ConvNeXt-Tiny
    111 -> 56 MB, under GitHub's 100 MB limit). Loading turns them back into 32-bit numbers."""
    saved = torch.load(path(source), map_location="cpu", weights_only=True)
    saved["model"] = {k: v.half() if v.is_floating_point() else v for k, v in saved["model"].items()}
    torch.save(saved, path(target))


if __name__ == "__main__":
    import sys

    if sys.argv[1:2] == ["publish"]:   # python -m agrisaarthi.model publish models/runs/convnext_tiny.pt models/convnext_tiny.pt
        publish(sys.argv[2], sys.argv[3])
