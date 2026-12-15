"""Step 6: a smaller model that runs without PyTorch, a GPU or internet.

Make it:  python -m agrisaarthi.offline make
Use it:   python -m agrisaarthi.offline leaf.jpg [en|te|hi]

Like the app, it needs no crop: the model names crop and disease, and refuses photos it does not support.
"""
import csv
import json
import random
import sys

import numpy as np
import yaml
from PIL import Image

from .config import CONFIG, path

SMALL = path(CONFIG["model"]["onnx"])
INFO = SMALL.with_suffix(".json")  # class names, temperature and threshold of the model it came from
OTHER = "Other___not_supported"
MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)


def prepare(image, size):
    """The same steps as eval_transform in model.py, using only Pillow and NumPy."""
    pixels = np.asarray(image.convert("RGB").resize((size, size), Image.Resampling.BILINEAR), dtype=np.float32) / 255
    return ((pixels - MEAN) / STD).transpose(2, 0, 1)[None]


def photos(split):
    with open(path(CONFIG["dataset"]["manifest"])) as f:
        return [r for r in csv.DictReader(f) if r["split"] == split]


def open_photo(row):
    return Image.open(path(CONFIG["dataset"]["images"]) / row["file"])


def make():
    """Export the model to ONNX, then store its weights in 8 bits instead of 32.

    The values passed between layers keep 16 bits. With 8 bits there too, accuracy
    fell from about 99% to 92% (base version), and the file was no smaller.
    """
    import torch
    from onnxruntime.quantization import CalibrationDataReader, QuantFormat, QuantType, quantize_static
    from onnxruntime.quantization.shape_inference import quant_pre_process

    from .model import load_trained_model

    model, classes, extras = load_trained_model("cpu")
    big, ready = SMALL.with_name("full.onnx"), SMALL.with_name("ready.onnx")
    size = extras["size"]
    torch.onnx.export(model, (torch.zeros(1, 3, size, size),), str(big), input_names=["image"],
                      output_names=["scores"], opset_version=17, dynamo=False)
    quant_pre_process(str(big), str(ready))

    class SomeTrainingPhotos(CalibrationDataReader):  # shows the tool how large the numbers get
        def __init__(self):
            self.rows = iter(random.Random(0).sample(photos("train"), 200))

        def get_next(self):
            row = next(self.rows, None)
            return {"image": prepare(open_photo(row), size)} if row else None

    quantize_static(str(ready), str(SMALL), SomeTrainingPhotos(), quant_format=QuantFormat.QDQ, per_channel=True,
                    activation_type=QuantType.QUInt16, weight_type=QuantType.QInt8,
                    op_types_to_quantize=["Conv", "Gemm", "MatMul"], extra_options={"UseQDQContribOps": True})
    INFO.write_text(json.dumps({"classes": classes, "temperature": extras["temperature"],
                                "threshold": extras["threshold"], "arch": extras["arch"], "size": size}, indent=1))

    # Same test photos for both files, so the loss from 8 bits is measured, not guessed.
    test = photos("test")
    results = {}
    for name, file in (("full_precision", big), ("int8", SMALL)):
        results[name] = {"megabytes": round(file.stat().st_size / 1e6, 1), **accuracy(file, test, classes, size)}
        print(name, results[name], flush=True)
    path("reports/offline_metrics.json").write_text(json.dumps(results, indent=2))
    ready.unlink()
    big.unlink()  # only the small one is needed


def run(image, size, file=SMALL, _sessions={}):
    """Raw scores of the 16 answers for one photo."""
    import onnxruntime

    if file not in _sessions:
        _sessions[file] = onnxruntime.InferenceSession(str(file), providers=["CPUExecutionProvider"])
    return _sessions[file].run(None, {"image": prepare(image, size)})[0][0]


def accuracy(file, rows, classes, size):
    right = {"lab": [], "field": [], "not_supported": []}
    for r in rows:
        group = "not_supported" if r["label"] == OTHER else r["domain"]
        right[group].append(classes[run(open_photo(r), size, file).argmax()] == r["label"])
    return {f"{group}_accuracy": round(float(np.mean(v)), 4) for group, v in right.items() if v}


def main(photo, language="en"):
    info = json.loads(INFO.read_text())
    scores = run(Image.open(photo), info["size"]) / info["temperature"]
    chances = np.exp(scores - scores.max())
    chances /= chances.sum()
    label, confidence = info["classes"][chances.argmax()], chances.max()
    book = yaml.safe_load(path("knowledge_base/advice.yaml").read_text(encoding="utf-8"))
    if label == OTHER:
        print("This photo is not a tomato, potato or capsicum leaf we can check.")
        return
    print(f"{book['diseases'][label]['name'][language]}  ({confidence:.0%})")
    if confidence < (info["threshold"] or CONFIG["gate"]["threshold"]):
        print("Not sure enough to give advice. Please ask an expert: Kisan Call Centre 1800-180-1551")
        return
    for number, step in enumerate(book["diseases"][label]["steps"], 1):
        print(f"{number}. {book['phrases'][step][language]}")


if __name__ == "__main__":
    make() if sys.argv[1:] == ["make"] else main(*sys.argv[1:])
