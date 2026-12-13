"""Diagnosis of one photo: prediction, confidence check, Grad-CAM heatmap and severity."""
from functools import lru_cache

import numpy as np
import torch
from matplotlib import colormaps
from PIL import Image

from .config import CONFIG
from .model import eval_transform, load_trained_model

CROPS = {"tomato": "Tomato", "potato": "Potato", "pepper": "Pepper,_bell"}
# These keep the leaf mostly green, so measuring spots by colour would mislead.
NO_SEVERITY = ("healthy", "Virus", "virus", "mite")


@lru_cache
def trained_model():
    return load_trained_model("cpu")


def predict_with_heatmap(image):
    """Return (class names, probabilities, heatmap from 0 to 1).

    Grad-CAM: take the last convolution layer, and weight each of its feature maps
    by how strongly it pushed the model towards the predicted class.
    """
    model, classes = trained_model()
    features = model.features(eval_transform(image).unsqueeze(0))
    features.retain_grad()
    scores = model.classifier(torch.flatten(model.avgpool(features), 1))
    scores[0, scores.argmax()].backward()

    weights = features.grad.mean(dim=(2, 3), keepdim=True)
    heatmap = (weights * features).sum(dim=1)[0].clamp(min=0).detach()
    model.zero_grad()
    return classes, scores.softmax(1)[0].detach().numpy(), (heatmap / (heatmap.max() + 1e-8)).numpy()


def draw_heatmap(image, heatmap):
    """Put the heatmap over the photo. Red = the area that mattered most."""
    mask = Image.fromarray((heatmap * 255).astype("uint8")).resize(image.size, Image.Resampling.BICUBIC)
    colours = colormaps["jet"](np.asarray(mask) / 255)[..., :3] * 255
    return Image.fromarray((0.55 * np.asarray(image) + 0.45 * colours).astype("uint8"))


def estimate_severity(image):
    """Rough share of the leaf that is not green. Works best on a plain background."""
    h, s, v = np.moveaxis(np.asarray(image.convert("HSV").resize((300, 300))).astype(float), 2, 0)
    hue = h * 360 / 255
    green = (hue > 65) & (hue < 170) & (s > 40) & (v > 30)
    spots = (hue <= 65) & (s > 50) & (v > 30)          # yellow, orange and brown
    leaf = green.sum() + spots.sum()
    if leaf < 0.05 * h.size:
        return None
    percent = round(100 * spots.sum() / leaf)
    return {"percent": percent, "level": "mild" if percent < 15 else "moderate" if percent < 40 else "severe"}


def check_confidence(label, confidence, crop):
    """The safety gate. Returns the reason to stop, or None if it is safe to continue."""
    if confidence < CONFIG["gate"]["threshold"]:
        return "low_confidence"
    if not label.startswith(CROPS[crop] + "___"):
        return "crop_mismatch"
    return None


def diagnose(image, crop):
    image = image.convert("RGB")
    classes, probabilities, heatmap = predict_with_heatmap(image)
    best = int(probabilities.argmax())
    label, confidence = classes[best], float(probabilities[best])
    healthy = label.endswith("healthy")
    return {
        "label": label,
        "confidence": round(confidence, 4),
        "healthy": healthy,
        "stopped_because": check_confidence(label, confidence, crop),
        "severity": None if label.endswith(NO_SEVERITY) else estimate_severity(image),
        "heatmap": draw_heatmap(image, heatmap),
    }
