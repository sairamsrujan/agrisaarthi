"""Step 1: build one dataset from many public sources.

Each source is downloaded, its labels are mapped to our 16 answers, every photo is
resized to at most 448 px, and one line per photo goes into data/manifest.csv.
Then near-duplicate photos are found across ALL sources, so a photo (or a copy of it
from another dataset) can never be in both training and testing.

Run on Colab (needs about 20 GB of disk):  python -m agrisaarthi.datasets
"""
import csv
import hashlib
import io
import json
import random
import re
import shutil
import subprocess
import tarfile
import zipfile
from collections import Counter, defaultdict
from multiprocessing import Pool
from pathlib import Path

import imagehash
import numpy as np
from PIL import Image, ImageOps

from .config import CONFIG, path
from .prepare_data import group_photos

OTHER = "Other___not_supported"          # the 16th answer: not one of our 15 crop problems
CLASSES = sorted([
    "Pepper,_bell___Bacterial_spot", "Pepper,_bell___healthy",
    "Potato___Early_blight", "Potato___Late_blight", "Potato___healthy",
    "Tomato___Bacterial_spot", "Tomato___Early_blight", "Tomato___Late_blight", "Tomato___Leaf_Mold",
    "Tomato___Septoria_leaf_spot", "Tomato___Spider_mites Two-spotted_spider_mite", "Tomato___Target_Spot",
    "Tomato___Tomato_Yellow_Leaf_Curl_Virus", "Tomato___Tomato_mosaic_virus", "Tomato___healthy",
]) + [OTHER]

D = CONFIG["dataset"]
RAW, OUT = path(D["raw"]), path(D["images"])
SIZE = D["max_side"]
# Crops kept out of training in EVERY source, to test that the 16th answer also refuses crops never seen.
# Words, because each dataset names them differently ("Soyabean leaf", "squash powdery mildew", "citrus canker").
UNSEEN_CROPS = ("soybean", "soyabean", "squash", "zucchini", "strawberry", "orange", "citrus", "raspberry", "blueberry")


def unseen_crop(file):
    """True if the photo shows a crop kept out of training. Stored names start with the class: '<class>__<photo>'."""
    kind = Path(file).name.split("__")[0].lower()
    return any(word in kind for word in UNSEEN_CROPS)


# ---------------------------------------------------------------- helpers

def run(*cmd, cwd=None):
    subprocess.run(cmd, cwd=cwd, check=True)


def download(url, target):
    target = Path(target)
    if not target.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        print("downloading", url, flush=True)
        part = target.with_name(target.name + ".part")   # renamed only when complete, so a stopped
        run("curl", "-sSfL", "--retry", "3", "-C", "-", "-o", str(part), url)   # download is resumed, not used
        part.rename(target)
    return target


def mendeley_files(dataset_id, folder):
    """The zip files of a Mendeley Data dataset, in data/raw/<folder>/, or the folders they were unzipped into.

    Mendeley protects its file downloads with a "are you human" check, which a program must not get past.
    So a person downloads the files once in a browser and saves them in that folder; this finds them there.
    Safari (and Windows' "Extract all") may unzip a download: a folder with the zip's name works too.
    """
    listing = subprocess.run(["curl", "-sSf", f"https://data.mendeley.com/public-api/datasets/{dataset_id}"],
                             check=True, capture_output=True, text=True).stdout
    names = [f["filename"] for f in json.loads(listing)["files"]]
    found, missing = [], []
    for n in names:
        zipped, unzipped = RAW / folder / n, RAW / folder / Path(n).stem
        found.append(zipped if zipped.exists() else unzipped)
        if not (zipped.exists() or unzipped.is_dir()):
            missing.append(n)
    if missing:
        raise RuntimeError(f"open https://data.mendeley.com/datasets/{dataset_id}/1 in a browser, download "
                           f"{', '.join(missing)} and save them in data/raw/{folder}/")
    return found


def photos_in(archive):
    """(path inside, file) for every photo in a zip file or in the folder it was unzipped into."""
    if archive.is_dir():
        for f in sorted(archive.rglob("*")):
            if is_image(f):
                yield f.relative_to(archive.parent).as_posix(), f
    else:
        with zipfile.ZipFile(archive) as z:
            for member in sorted(z.namelist()):
                if is_image(Path(member)):
                    yield member, io.BytesIO(z.read(member))


def trim_black_bars(image):
    """Cut off black bars around a photo. PLDD-UP pads many photos to a square with black; only that potato
    source has them, so the model could learn "black bars = potato" instead of the disease."""
    grey = np.asarray(image.convert("L"), dtype=float)
    rows, cols = np.nonzero(grey.mean(axis=1) > 12)[0], np.nonzero(grey.mean(axis=0) > 12)[0]
    if len(rows) == 0 or len(cols) == 0:
        return image
    box = (cols[0], rows[0], cols[-1] + 1, rows[-1] + 1)
    kept = (box[2] - box[0]) * (box[3] - box[1]) / (image.width * image.height)
    return image.crop(box) if kept > 0.3 else image


def save(image_file, source, name, trim=False):
    """Resize one photo and store it as data/images/<source>/<name>.jpg. Returns the stored path or None."""
    target = OUT / source / (re.sub(r"[^A-Za-z0-9_.-]+", "_", name) + ".jpg")
    if target.exists():
        return target
    try:
        image = ImageOps.exif_transpose(Image.open(image_file)).convert("RGB")
    except Exception:
        return None  # broken or unreadable file
    if trim:
        image = trim_black_bars(image)
    image.thumbnail((SIZE, SIZE))
    target.parent.mkdir(parents=True, exist_ok=True)
    image.save(target, quality=90)
    return target


def row(file, source, domain, label, group, split=""):
    return {"file": file.relative_to(OUT).as_posix(), "source": source, "domain": domain,
            "label": label, "group": f"{source}:{group}", "split": split}


def is_image(p):
    return p.suffix.lower() in (".jpg", ".jpeg", ".png", ".bmp", ".webp")


# ---------------------------------------------------------------- sources

def plantvillage():
    """Lab photos. Our 15 classes, plus 300 photos of each other crop disease for the 16th answer."""
    repo = RAW / "plantvillage"
    if not repo.exists():
        run("git", "clone", "--quiet", "--depth", "1", "--filter=blob:none", "--sparse",
            "https://github.com/spMohanty/PlantVillage-Dataset.git", str(repo))
        run("git", "sparse-checkout", "set", "--no-cone", "/leaf-map.json", "/raw/color/", cwd=repo)
    leaf_map = {k.lower(): v for k, v in json.loads((repo / "leaf-map.json").read_text()).items()}
    rows, rng = [], random.Random(0)
    for folder in sorted(p for p in (repo / "raw/color").iterdir() if p.is_dir()):  # skip files like .DS_Store
        files = sorted(f for f in folder.iterdir() if is_image(f))
        ours = folder.name in CLASSES
        if not ours:
            files = rng.sample(files, min(300, len(files)))
        label = folder.name if ours else OTHER
        for group, members in group_photos(files, folder.name, leaf_map).items():
            for f in members:
                stored = save(f, "plantvillage", f"{folder.name}__{f.stem}")
                if stored:
                    rows.append(row(stored, "plantvillage", "lab", label, group))
    return rows


PLANTDOC = {
    "Bell_pepper leaf": "Pepper,_bell___healthy", "Bell_pepper leaf spot": "Pepper,_bell___Bacterial_spot",
    "Potato leaf early blight": "Potato___Early_blight", "Potato leaf late blight": "Potato___Late_blight",
    "Tomato leaf": "Tomato___healthy", "Tomato leaf bacterial spot": "Tomato___Bacterial_spot",
    "Tomato Early blight leaf": "Tomato___Early_blight", "Tomato leaf late blight": "Tomato___Late_blight",
    "Tomato mold leaf": "Tomato___Leaf_Mold", "Tomato Septoria leaf spot": "Tomato___Septoria_leaf_spot",
    "Tomato leaf yellow virus": "Tomato___Tomato_Yellow_Leaf_Curl_Virus",
    "Tomato leaf mosaic virus": "Tomato___Tomato_mosaic_virus",
    "Tomato two spotted spider mites leaf": "Tomato___Spider_mites Two-spotted_spider_mite",
}


def plantdoc():
    """Real-world photos (CC BY 4.0). Other crops in it become the 16th answer."""
    repo = RAW / "plantdoc"
    if not repo.exists():
        run("git", "clone", "--quiet", "--depth", "1", "https://github.com/pratikkayal/PlantDoc-Dataset.git", str(repo))
    rows = []
    for f in sorted(repo.glob("*/*/*")):
        if is_image(f):
            stored = save(f, "plantdoc", f"{f.parent.name}__{f.stem}")
            if stored:
                rows.append(row(stored, "plantdoc", "field", PLANTDOC.get(f.parent.name, OTHER), f.stem))
    return rows


def plantwild_label(name):
    """PlantWild folder names look like 'tomato early blight' or 'potato leaf'. Map them by keywords."""
    n = name.lower().replace("_", " ")
    crop = "Tomato" if "tomato" in n else "Potato" if "potato" in n else \
        "Pepper,_bell" if ("bell pepper" in n or "pepper" in n and "black pepper" not in n) else None
    if crop is None:
        return OTHER
    rules = [("early blight", "Early_blight"), ("late blight", "Late_blight"), ("leaf mold", "Leaf_Mold"),
             ("leaf mould", "Leaf_Mold"), ("septoria", "Septoria_leaf_spot"), ("bacterial", "Bacterial_spot"),
             ("yellow leaf curl", "Tomato_Yellow_Leaf_Curl_Virus"), ("mosaic", "Tomato_mosaic_virus"),
             ("spider mite", "Spider_mites Two-spotted_spider_mite"), ("target spot", "Target_Spot")]
    if crop == "Pepper,_bell" and ("leaf spot" in n or "bacterial" in n):
        return "Pepper,_bell___Bacterial_spot"
    for word, disease in rules:
        if word in n and f"{crop}___{disease}" in CLASSES:
            return f"{crop}___{disease}"
    if n.strip() in (f"{crop.split(',')[0].lower()} leaf", "bell pepper leaf", "tomato leaf", "potato leaf"):
        return f"{crop}___healthy"
    return OTHER  # a crop we know, but a problem we do not cover (for example leaf miner)


def plantwild():
    """Web photos, v1 with the authors' official split (CC BY-NC-ND 4.0: research use only)."""
    folder = RAW / "plantwild"
    archive = download("https://huggingface.co/datasets/uqtwei2/PlantWild/resolve/main/plantwild.zip", folder / "plantwild.zip")
    if not (folder / "unzipped").exists():
        with zipfile.ZipFile(archive) as z:
            z.extractall(folder / "unzipped")
    images = next(p for p in (folder / "unzipped").rglob("images") if p.is_dir())
    official = {}
    split_file = next((folder / "unzipped").rglob("trainval.txt"), None)
    if split_file:  # the authors' split, lines "<class>/<file>=<class id>=<mode>": mode 0 = test, 1 = train, 2 = val
        for line in split_file.read_text().splitlines():
            parts = line.strip().rsplit("=", 2)
            if len(parts) == 3:
                official[parts[0]] = {"0": "test", "1": "train", "2": "val"}[parts[2]]
    rows, mapping = [], {}
    for class_dir in sorted(p for p in images.iterdir() if p.is_dir()):
        label = mapping[class_dir.name] = plantwild_label(class_dir.name)
        for f in sorted(class_dir.iterdir()):
            if is_image(f):
                stored = save(f, "plantwild", f"{class_dir.name}__{f.stem}")
                if stored:
                    split = official.get(f"{class_dir.name}/{f.name}", "")
                    rows.append(row(stored, "plantwild", "field", label, f"{class_dir.name}/{f.stem}", split))
    (RAW / "plantwild_mapping.json").write_text(json.dumps(mapping, indent=1))
    return rows


def pldd_up():
    """15,519 potato field photos from Uttar Pradesh, India (CC BY 4.0)."""
    labels = {"EB": "Potato___Early_blight", "LB": "Potato___Late_blight", "Healthy": "Potato___healthy"}
    rows = []
    for archive in mendeley_files("3j4nfkvp2n", "pldd_up"):
        kind = Path(archive.name).stem          # EB, Healthy or LB
        for inside, photo in photos_in(archive):
            stored = save(photo, "pldd_up", f"{kind}__{Path(inside).stem}", trim=True)
            if stored:
                rows.append(row(stored, "pldd_up", "field", labels[kind], f"{kind}/{Path(inside).stem}"))
    return rows


def tomato_village():
    """Tomato field photos from Rajasthan, India. Problems we do not cover (leaf miner, nutrient deficiencies,
    spotted wilt) become the 16th answer.

    341 photos come with 7 rotated or flipped copies each (IMG..._1.jpg to _7.jpg), and the authors' split puts
    copies of one photo in train AND test. So only the original photo is kept, and it gets our own split."""
    repo = RAW / "tomato_village"
    if not repo.exists():
        run("git", "clone", "--quiet", "--depth", "1", "--filter=blob:none", "--sparse",
            "https://github.com/mamta-joshi-gehlot/Tomato-Village.git", str(repo))
        run("git", "sparse-checkout", "set", "Variant-a(Multiclass Classification)", cwd=repo)
    labels = {"Early_blight": "Tomato___Early_blight", "Late_blight": "Tomato___Late_blight", "Healthy": "Tomato___healthy"}
    originals = {}
    for f in sorted((repo / "Variant-a(Multiclass Classification)").glob("*/*/*")):
        if is_image(f):
            original = (f.parent.name, re.sub(r"_\d+$", "", f.stem))
            if original not in originals or f.stem == original[1]:   # the file without _1.._7, if there is one
                originals[original] = f
    rows = []
    for (cls, name), f in sorted(originals.items()):
        stored = save(f, "tomato_village", f"{cls}__{name}")
        if stored:
            rows.append(row(stored, "tomato_village", "field", labels.get(cls, OTHER), f"{cls}/{name}"))
    return rows


def peru_potato():
    """484 potato field photos from Cajamarca, Peru (CC BY 4.0). Never trained on: a fully unseen source."""
    rows = []
    for archive in mendeley_files("kh8xjh2zyh", "peru"):
        for inside, photo in photos_in(archive):      # folders "Health" and "Phytophthora" (late blight)
            low = inside.lower()
            label = "Potato___Late_blight" if ("phytophthora" in low or "blight" in low) else \
                "Potato___healthy" if "health" in low else None
            if label:
                kind = label.split("___")[1]
                stored = save(photo, "peru", f"{kind}__{Path(inside).stem}")
                if stored:
                    rows.append(row(stored, "peru", "field", label, f"{kind}/{Path(inside).stem}", "heldout"))
    return rows


def imagenette():
    """3,000 everyday photos that are not plants (a 10-class ImageNet subset), for the 16th answer."""
    archive = download("https://s3.amazonaws.com/fast-ai-imageclas/imagenette2-160.tgz", RAW / "imagenette.tgz")
    rows, rng = [], random.Random(1)
    with tarfile.open(archive) as tar:
        members = [m for m in tar.getmembers() if m.isfile() and m.name.endswith(".JPEG")]
        for m in rng.sample(members, 3000):
            stored = save(tar.extractfile(m), "imagenette", Path(m.name).stem)
            if stored:
                rows.append(row(stored, "imagenette", "nonplant", OTHER, Path(m.name).stem))
    return rows


# ---------------------------------------------------------------- web photos that are not leaves

LEAF = ["a photo of a plant leaf", "a close-up photo of a diseased leaf", "a photo of leaves on a plant",
        "a photo of a plant with leaves in a field"]
NOT_LEAF = ["a photo of a tomato fruit", "a photo of a pepper fruit", "a photo of potato tubers",
            "a drawing or illustration of a plant", "a collage of several photos", "a slide or poster with text",
            "a photo of vegetables in a market"]


def leaf_chance(rows):
    """Web photos labelled with a leaf disease sometimes show the fruit, a drawing or a collage. CLIP (OpenAI's
    image-text model, MIT licence) compares each photo with the short descriptions above; the chance of 'leaf' is
    the share that goes to the LEAF descriptions. Results are kept in data/raw/leaf_chance.json."""
    cache_file = RAW / "leaf_chance.json"
    cache = json.loads(cache_file.read_text()) if cache_file.exists() else {}
    todo = [r["file"] for r in rows if r["file"] not in cache]
    if todo:
        import torch
        from transformers import CLIPModel, CLIPProcessor
        model = CLIPModel.from_pretrained("openai/clip-vit-base-patch16").eval()
        processor = CLIPProcessor.from_pretrained("openai/clip-vit-base-patch16")
        with torch.no_grad():
            for start in range(0, len(todo), 64):
                files = todo[start:start + 64]
                images = [Image.open(OUT / f).convert("RGB") for f in files]
                scores = model(**processor(text=LEAF + NOT_LEAF, images=images, return_tensors="pt", padding=True))
                chances = scores.logits_per_image.softmax(-1)[:, :len(LEAF)].sum(-1)
                cache.update({f: round(float(c), 3) for f, c in zip(files, chances)})
        cache_file.write_text(json.dumps(cache))
    return {r["file"]: cache[r["file"]] for r in rows}


def drop_non_leaves(rows):
    """Drop a web photo of one of our 15 answers when CLIP's leaf chance is below 0.15.
    Why 0.15: looking at sample sheets (2026-12-16), photos below it were almost all fruits, tubers and drawings
    (561 photos); between 0.15 and 0.5 most were real plants and leaves, so they stay.
    Photos of the 16th answer are not checked: a fruit or a drawing is 'not supported' anyway."""
    check = [r for r in rows if r["source"] in ("plantwild", "plantdoc") and r["label"] != OTHER]
    chance = leaf_chance(check)
    dropped = {f for f, c in chance.items() if c < 0.15}
    print(f"not a leaf (CLIP): {len(dropped)} of {len(check)} web photos dropped", flush=True)
    return [r for r in rows if r["file"] not in dropped], dropped


SOURCES = {"plantvillage": plantvillage, "plantdoc": plantdoc, "plantwild": plantwild, "pldd_up": pldd_up,
           "tomato_village": tomato_village, "peru": peru_potato, "imagenette": imagenette}


# ---------------------------------------------------------------- duplicates and splits

def phash(file):
    return int(str(imagehash.phash(Image.open(OUT / file))), 16)


def merge_near_duplicates(rows, max_distance=4):
    """Perceptual hash of every photo (64 bits). Photos whose hashes differ in at most max_distance bits are
    near-duplicates and get one group; so do photos of the same leaf. Every photo is compared with every other.

    Why 4: measured on these photos (2026-12-15), at 6 the plain lab background made different crops look alike,
    and chains of such matches dropped 3,400 good PlantVillage photos. At 4 the largest cluster has 8 photos,
    and the matches across labels are real copies (the same web photo in PlantDoc and PlantWild)."""
    with Pool() as pool:  # all CPU cores
        hashes = np.array(pool.map(phash, [r["file"] for r in rows], chunksize=200), dtype=np.uint64)
    parent = list(range(len(rows)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    by_group = defaultdict(list)
    for i, r in enumerate(rows):
        by_group[r["group"]].append(i)
    for members in by_group.values():            # photos of the same leaf stay together
        for i in members[1:]:
            parent[find(i)] = find(members[0])
    for start in range(0, len(rows), 1000):      # 1000 photos at a time against all later ones
        block = hashes[start:start + 1000, None] ^ hashes[None, start:]
        for a, b in zip(*np.nonzero(np.bitwise_count(block) <= max_distance)):
            i, j = start + a, start + b
            if i < j:
                parent[find(i)] = find(j)
    clusters = defaultdict(list)
    for i in range(len(rows)):
        clusters[find(i)].append(i)
    return list(clusters.values())


def assign_splits(rows, clusters):
    """Each cluster gets one split. Clusters with two different labels are dropped (nobody knows which is right).
    A cluster touching a test photo goes to test, so a copy of a test photo is never trained on.
    Otherwise the split comes from a hash of the cluster's group names (with the seed), not from a running random
    number, so adding a new dataset later never moves the other photos between train and test."""
    kept, dropped = [], 0
    order = {"heldout": 0, "test": 1, "val": 2, "train": 3, "": 4}
    for members in clusters:
        labels = {rows[i]["label"] for i in members}
        if len(labels) > 1:
            dropped += len(members)
            continue
        fixed = min((rows[i]["split"] for i in members), key=order.get)
        if not fixed:
            name = f"{CONFIG['data']['seed']}:{min(rows[i]['group'] for i in members)}"
            x = int(hashlib.md5(name.encode()).hexdigest(), 16) / 16 ** 32   # a fixed number from 0 to 1
            fixed = "test" if x < 0.15 else "val" if x < 0.25 else "train"
        for i in members:
            kept.append({**rows[i], "split": fixed})
    return kept, dropped


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    for name, build in SOURCES.items():
        try:
            got = build()
            rows += got
            print(f"{name:16s} {len(got):6d} photos", flush=True)
        except Exception as error:  # a dead link must not stop the others
            print(f"{name:16s} SKIPPED: {error}", flush=True)
    rows, not_leaves = drop_non_leaves(rows)
    for r in rows:  # crops kept out of training are only ever test photos, from every source
        if r["label"] == OTHER and unseen_crop(r["file"]):
            r["split"] = "test"
    if not any(r["split"] for r in rows if r["source"] == "plantwild"):
        raise RuntimeError("PlantWild's official split was not read")
    clusters = merge_near_duplicates(rows)
    rows, dropped = assign_splits(rows, clusters)
    with open(path(D["manifest"]), "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["file", "source", "domain", "label", "group", "split"])
        writer.writeheader()
        writer.writerows(rows)
    summary = {
        "photos": len(rows), "dropped_conflicting_duplicates": dropped, "dropped_not_a_leaf": len(not_leaves),
        "by_split": Counter(r["split"] for r in rows),
        "by_source_split": Counter(f"{r['source']}/{r['split']}" for r in rows),
        "by_label": Counter(r["label"] for r in rows),
    }
    path("reports").mkdir(exist_ok=True)
    path("reports/dataset_summary.json").write_text(json.dumps(summary, indent=1, sort_keys=True))
    print(json.dumps(summary, indent=1, sort_keys=True))


if __name__ == "__main__":
    main()
