"""Diagnosis of one photo: crop and disease, calibrated confidence, safety gate, Grad-CAM heatmap, severity.

The farmer does not choose the crop: the model recognises crop and disease together.
A 16th answer, "not one of our 15", lets it refuse other crops and photos that are not leaves.
"""
from functools import lru_cache

import numpy as np
import torch
from matplotlib import colormaps
from PIL import Image

from .config import CONFIG
from .model import eval_transform, load_trained_model

OTHER = "Other___not_supported"
UNCERTAIN = "UNCERTAIN__needs_review"          # the report's name for a gated (unsure) diagnosis
CROP_NAMES = {"Tomato": "tomato", "Potato": "potato", "Pepper,_bell": "pepper"}
# These keep the leaf mostly green, so measuring spots by colour would mislead.
NO_SEVERITY = ("healthy", "Virus", "virus", "mite")


@lru_cache
def trained_model():
    """(model, class names, extras). Extras hold the temperature and threshold found by evaluate.py."""
    return load_trained_model("cpu")


def threshold():
    found = trained_model()[2].get("threshold")
    return float(found) if found else CONFIG["gate"]["threshold"]


def heatmap_layer(model):
    """The last layer that still knows WHERE things are in the photo."""
    if hasattr(model, "body"):          # DINOv2: its patch tokens, after the final normalisation
        return model.body.layernorm
    if hasattr(model, "features"):      # EfficientNet, MobileNet, ConvNeXt
        return model.features[-1]
    return model.layer4                 # ResNet


def predict_with_heatmap(image):
    """Return (class names, calibrated probabilities, heatmap from 0 to 1).

    Grad-CAM: take the heatmap layer's feature maps, and weight each one by how strongly it pushed the model
    towards the predicted class. A transformer gives a list of patch tokens; they are put back into their grid.
    """
    model, classes, extras = trained_model()
    seen = {}
    hook = heatmap_layer(model).register_forward_hook(lambda module, inputs, output: seen.update(maps=output))
    try:
        scores = model(eval_transform(extras["size"])(image).unsqueeze(0))
    finally:
        hook.remove()
    maps = seen["maps"]
    maps.retain_grad()
    scores[0, scores.argmax()].backward()
    grads = maps.grad
    if maps.dim() == 3:                 # [summary token, 16 x 16 patch tokens] -> a 16 x 16 grid
        side = int((maps.shape[1] - 1) ** 0.5)
        maps, grads = (t[:, 1:].transpose(1, 2).reshape(1, -1, side, side) for t in (maps, grads))
    weights = grads.mean(dim=(2, 3), keepdim=True)
    heatmap = (weights * maps).sum(dim=1)[0].clamp(min=0).detach()
    model.zero_grad()
    probabilities = (scores / extras.get("temperature", 1.0)).softmax(1)[0].detach().numpy()
    return classes, probabilities, (heatmap / (heatmap.max() + 1e-8)).numpy()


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


def check_confidence(label, confidence, limit):
    """The safety gate. Returns the reason to stop, or None if it is safe to give advice."""
    if label == OTHER:
        return "not_supported"
    if confidence < limit:
        return "low_confidence"
    return None


def crop_of(label):
    return CROP_NAMES.get(label.split("___")[0])


def diagnose(image):
    image = image.convert("RGB")
    classes, probabilities, heatmap = predict_with_heatmap(image)
    order = np.argsort(-probabilities)
    label, confidence = classes[order[0]], float(probabilities[order[0]])
    limit = threshold()
    stopped = check_confidence(label, confidence, limit)
    return {
        "label": label,
        "status": "ok" if stopped is None else "not_supported" if stopped == "not_supported" else UNCERTAIN,
        "crop": crop_of(label),
        "confidence": round(confidence, 4),
        "threshold": round(limit, 4),
        "alternatives": [{"label": classes[i], "confidence": round(float(probabilities[i]), 4)}
                         for i in order[1:3] if classes[i] != OTHER],
        "healthy": label.endswith("healthy"),
        "stopped_because": stopped,
        "severity": None if stopped == "not_supported" or label.endswith(NO_SEVERITY) else estimate_severity(image),
        "heatmap": draw_heatmap(image, heatmap),
    }
