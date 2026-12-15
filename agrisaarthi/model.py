"""The disease model (EfficientNet-B3) and its image preprocessing."""
import sys

import torch
from torch import nn
from torchvision import models, transforms

from .config import CONFIG, path

SIZE = CONFIG["model"]["image_size"]
MEAN, STD = [0.485, 0.456, 0.406], [0.229, 0.224, 0.225]  # ImageNet values

# Used for validation, testing and the app.
eval_transform = transforms.Compose([
    transforms.Resize((SIZE, SIZE)),
    transforms.ToTensor(),
    transforms.Normalize(MEAN, STD),
])

# Training photos are changed a little each time, so the model does not memorise them.
train_transform = transforms.Compose([
    transforms.RandomResizedCrop(SIZE, scale=(0.6, 1.0)),
    transforms.RandomHorizontalFlip(),
    transforms.RandomVerticalFlip(),
    transforms.RandomRotation(30),
    transforms.ColorJitter(brightness=0.3, contrast=0.3, saturation=0.2, hue=0.02),
    transforms.ToTensor(),
    transforms.Normalize(MEAN, STD),
])


def get_device():
    if torch.cuda.is_available():
        return "cuda"
    return "mps" if torch.backends.mps.is_available() else "cpu"


def build_model(num_classes, pretrained, arch="efficientnet_b3"):
    """EfficientNet-B3 (main model) or a comparison model, with a new final layer for our classes."""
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
    else:
        raise ValueError(arch)
    return model


def load_trained_model(device="cpu", checkpoint=CONFIG["model"]["checkpoint"]):
    """Return (model, class names, extras) from a saved checkpoint. Extras hold the temperature and threshold."""
    saved = torch.load(path(checkpoint), map_location=device, weights_only=True)
    model = build_model(len(saved["classes"]), pretrained=False, arch=saved.get("arch", "efficientnet_b3"))
    model.load_state_dict(saved["model"])
    extras = {"temperature": saved.get("temperature", 1.0), "threshold": saved.get("threshold"), "arch": saved.get("arch")}
    return model.to(device).eval(), saved["classes"], extras
