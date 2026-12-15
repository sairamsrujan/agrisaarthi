"""Step 6: a smaller model that runs without PyTorch, a GPU or internet.

Make it:  python -m agrisaarthi.offline make
Use it:   python -m agrisaarthi.offline leaf.jpg tomato te
"""
import csv
import random
import sys

import numpy as np
import yaml
from PIL import Image

from .config import CONFIG, path

SMALL = path(CONFIG["model"]["onnx"])
MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)


def prepare(image):
    """The same steps as eval_transform in model.py, using only Pillow and NumPy."""
    size = CONFIG["model"]["image_size"]
    pixels = np.asarray(image.convert("RGB").resize((size, size), Image.Resampling.BILINEAR), dtype=np.float32) / 255
    return ((pixels - MEAN) / STD).transpose(2, 0, 1)[None]


def make():
    """Export the model to ONNX, then store its weights in 8 bits instead of 32.

    The values passed between layers keep 16 bits. With 8 bits there too, accuracy
    fell from about 99% to 92%, and the file was no smaller.
    """
    import torch
    from onnxruntime.quantization import CalibrationDataReader, QuantFormat, QuantType, quantize_static
    from onnxruntime.quantization.shape_inference import quant_pre_process

    from .model import load_trained_model

    model, classes, _ = load_trained_model("cpu")
    big, ready = SMALL.with_name("efficientnet_b3.onnx"), SMALL.with_name("ready.onnx")
    size = CONFIG["model"]["image_size"]
    torch.onnx.export(model, (torch.zeros(1, 3, size, size),), str(big), input_names=["image"],
                      output_names=["scores"], opset_version=17, dynamo=False)
    quant_pre_process(str(big), str(ready))

    class SomeTrainingPhotos(CalibrationDataReader):  # shows the tool how large the numbers get
        def __init__(self):
            with open(path(CONFIG["data"]["splits"])) as f:
                files = [r["file"] for r in csv.DictReader(f) if r["split"] == "train"]
            self.files = iter(random.Random(0).sample(files, 150))

        def get_next(self):
            file = next(self.files, None)
            return {"image": prepare(Image.open(path(CONFIG["data"]["images"]) / file))} if file else None

    quantize_static(str(ready), str(SMALL), SomeTrainingPhotos(), quant_format=QuantFormat.QDQ, per_channel=True,
                    activation_type=QuantType.QUInt16, weight_type=QuantType.QInt8,
                    op_types_to_quantize=["Conv", "Gemm"], extra_options={"UseQDQContribOps": True})
    SMALL.with_suffix(".classes.txt").write_text("\n".join(classes))
    for file in (big, SMALL):
        print(f"{file.name}: {file.stat().st_size / 1e6:.1f} MB, test accuracy {accuracy(file):.4f}")
    ready.unlink()
    big.unlink()  # only the small one is needed


def run(image, file=SMALL, _sessions={}):
    import onnxruntime

    if file not in _sessions:
        _sessions[file] = onnxruntime.InferenceSession(str(file), providers=["CPUExecutionProvider"])
    scores = _sessions[file].run(None, {"image": prepare(image)})[0][0]
    exp = np.exp(scores - scores.max())
    return exp / exp.sum()


def accuracy(file):
    classes = SMALL.with_suffix(".classes.txt").read_text().splitlines()
    with open(path(CONFIG["data"]["splits"])) as f:
        rows = [r for r in csv.DictReader(f) if r["split"] == "test"]
    return np.mean([classes[run(Image.open(path(CONFIG["data"]["images"]) / r["file"]), file).argmax()] == r["label"]
                    for r in rows])


def main(photo, crop, language="en"):
    crops = {"tomato": "Tomato", "potato": "Potato", "pepper": "Pepper,_bell"}
    classes = SMALL.with_suffix(".classes.txt").read_text().splitlines()
    book = yaml.safe_load(path("knowledge_base/advice.yaml").read_text(encoding="utf-8"))
    chances = run(Image.open(photo))
    label, confidence = classes[chances.argmax()], chances.max()
    print(f"{book['diseases'][label]['name'][language]}  ({confidence:.0%})")
    if confidence < CONFIG["gate"]["threshold"] or not label.startswith(crops[crop] + "___"):
        print("Not sure enough to give advice. Please ask an expert: Kisan Call Centre 1800-180-1551")
        return
    for number, step in enumerate(book["diseases"][label]["steps"], 1):
        print(f"{number}. {book['phrases'][step][language]}")


if __name__ == "__main__":
    make() if sys.argv[1:] == ["make"] else main(*sys.argv[1:])
