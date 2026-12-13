"""Step 1: split the images 80/10/10 into train, validation and test.

Each leaf was photographed several times. If photos of one leaf were in both
train and test, the test score would be too high. So we first put photos of the
same leaf into one group, then give the whole group to a single split.

Run:  python -m agrisaarthi.prepare_data
"""
import csv
import json
import random
import re
from collections import Counter, defaultdict

from .config import CONFIG, path

BLOCK = 20  # photos without a leaf ID: this many neighbours stay together


def photo_name(file):
    """'uuid___RS_HL 1234.JPG' -> 'rs_hl 1234' (the name used in leaf-map.json)."""
    name = file.stem.split("___")[-1].replace("_final_masked", "").strip().lower()
    return name.replace("com.g_tgs_fl", "com.g_fl")


def group_photos(files, label, leaf_map):
    """Return {group name: [files]} for one class."""
    groups = defaultdict(list)
    numbered = defaultdict(list)
    for file in files:
        name = photo_name(file)
        ids = [i for i in leaf_map.get(name, []) if i.lower().startswith(label.lower() + ":::")]
        leaf_number = re.search(r"^(gh\w*) leaf (\d+)", name)
        if ids:                                  # 1. official leaf ID
            groups[ids[0]].append(file)
        elif leaf_number:                        # 2. leaf number in the file name
            groups[f"{label}:::{leaf_number[0]}"].append(file)
        else:                                    # 3. camera number, grouped below
            numbers = [int(n) for n in re.findall(r"\d+", name)] or [0]
            numbered[re.sub(r"\d+", "#", name)].append((numbers[-1], file))
    # Photos taken one after another usually show the same leaf.
    for series, items in numbered.items():
        for i, (_, file) in enumerate(sorted(items)):
            groups[f"{label}:::{series}-block{i // BLOCK}"].append(file)
    return groups


def main():
    images = path(CONFIG["data"]["images"])
    leaf_map = {k.lower(): v for k, v in json.loads(path(CONFIG["data"]["leaf_map"]).read_text()).items()}
    rng = random.Random(CONFIG["data"]["seed"])
    rows = []

    for folder in sorted(p for p in images.iterdir() if p.is_dir()):
        files = sorted(f for f in folder.iterdir() if f.suffix.lower() in (".jpg", ".jpeg", ".png"))
        groups = sorted(group_photos(files, folder.name, leaf_map).items())
        rng.shuffle(groups)
        target = len(files) * 0.10
        count = Counter()
        for group, members in groups:
            split = "test" if count["test"] < target else "val" if count["val"] < target else "train"
            count[split] += len(members)
            rows += [(f.relative_to(images).as_posix(), folder.name, group, split) for f in members]
        print(f"{folder.name:50s} train={count['train']:5d} val={count['val']:4d} test={count['test']:4d}")

    with open(path(CONFIG["data"]["splits"]), "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["file", "label", "group", "split"])
        writer.writerows(rows)
    print("Total:", dict(Counter(r[3] for r in rows)))


if __name__ == "__main__":
    main()
