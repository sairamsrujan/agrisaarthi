"""Builds notebooks/train_colab.ipynb with the current project code inside it.
Run again after changing the code:  python tools/make_colab_notebook.py"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILES = ["config.yaml", "agrisaarthi/__init__.py", "agrisaarthi/config.py", "agrisaarthi/prepare_data.py",
         "agrisaarthi/model.py", "agrisaarthi/datasets.py", "agrisaarthi/train.py", "agrisaarthi/evaluate.py"]


def md(text):
    return {"cell_type": "markdown", "metadata": {}, "source": text}


def code(text):
    return {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": text}


cells = [
    md("# AgriSaarthi: build the dataset, train and evaluate on a free Colab GPU\n"
       "Run the cells in order. Everything is saved to Google Drive (`MyDrive/agrisaarthi`), "
       "so after a disconnect just run the cells again: finished steps are skipped and training resumes."),
    code("!nvidia-smi --query-gpu=name,memory.total --format=csv\n"
         "from google.colab import drive\ndrive.mount('/content/drive')\n"
         "import os\nDRIVE = '/content/drive/MyDrive/agrisaarthi'\n"
         "os.makedirs(DRIVE + '/models', exist_ok=True)\nos.makedirs('/content/agrisaarthi', exist_ok=True)\n"
         "%cd /content/agrisaarthi"),
    code("!pip -q install imagehash python-dotenv pyyaml"),
    md("## Project code (written by `tools/make_colab_notebook.py`)"),
]
for name in FILES:
    cells.append(code(f"%%writefile {name}\n" + (ROOT / name).read_text()))
    if name == "config.yaml":
        cells.insert(-1, code("!mkdir -p agrisaarthi"))
cells += [
    md("## 1. Dataset (about 30-45 minutes the first time; later it is restored from Drive)"),
    code("import os\nif os.path.exists(DRIVE + '/dataset.tar'):\n"
         "    !tar -xf {DRIVE}/dataset.tar -C /content/agrisaarthi\nelse:\n"
         "    !python -m agrisaarthi.datasets\n"
         "    !tar -cf {DRIVE}/dataset.tar data/images data/manifest.csv reports/dataset_summary.json data/raw/plantwild_mapping.json\n"
         "!head -c 3000 reports/dataset_summary.json"),
    md("## 2. Main model: EfficientNet-B3 (about 1-1.5 hours)"),
    code("!python -m agrisaarthi.train --out {DRIVE}/models --resume"),
    code("!python -m agrisaarthi.evaluate {DRIVE}/models/efficientnet_b3.pt\n!mkdir -p {DRIVE}/reports && cp -r reports/* {DRIVE}/reports/"),
    md("## 3. Comparisons for the paper (shorter, 10 epochs each)"),
    code("for extra in ['--arch mobilenet_v3_large', '--arch resnet50', '--lab-only', '--no-other']:\n"
         "    !python -m agrisaarthi.train --out {DRIVE}/models --resume --epochs 10 {extra}"),
    code("for name in ['mobilenet_v3_large', 'resnet50', 'efficientnet_b3_labonly', 'efficientnet_b3_noother']:\n"
         "    !python -m agrisaarthi.evaluate {DRIVE}/models/{name}.pt\n"
         "!cp -r reports/* {DRIVE}/reports/"),
    md("## 4. Package results for the laptop"),
    code("!cd {DRIVE} && zip -qr results.zip models/*.pt reports -x 'models/*_last.pt' && ls -la {DRIVE}/results.zip"),
]
notebook = {"cells": cells, "metadata": {"accelerator": "GPU", "colab": {"provenance": []},
            "kernelspec": {"display_name": "Python 3", "name": "python3"}}, "nbformat": 4, "nbformat_minor": 0}
(ROOT / "notebooks").mkdir(exist_ok=True)
(ROOT / "notebooks/train_colab.ipynb").write_text(json.dumps(notebook, indent=1))
print("wrote notebooks/train_colab.ipynb with", len(cells), "cells")
