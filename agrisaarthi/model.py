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


def build_model(num_classes, pretrained):
    """EfficientNet-B3 with a new final layer for our classes."""
    weights = models.EfficientNet_B3_Weights.IMAGENET1K_V1 if pretrained else None
    model = models.efficientnet_b3(weights=weights)
    model.classifier = nn.Sequential(
        nn.Dropout(CONFIG["model"]["dropout"]),
        nn.Linear(model.classifier[1].in_features, num_classes),
    )
    return model


def model_to_test():
    """Add the word "lab" to a test command to measure the model from before field practice."""
    name = "lab" if "lab" in sys.argv else "final"
    reports = path("reports") / f"{name}_model"
    reports.mkdir(parents=True, exist_ok=True)
    return CONFIG["model"]["lab_checkpoint" if name == "lab" else "checkpoint"], reports


def load_trained_model(device="cpu", checkpoint=CONFIG["model"]["checkpoint"]):
    """Return (model, class names) from a saved checkpoint."""
    saved = torch.load(path(checkpoint), map_location=device, weights_only=True)
    model = build_model(len(saved["classes"]), pretrained=False)
    model.load_state_dict(saved["model"])
    return model.to(device).eval(), saved["classes"]
