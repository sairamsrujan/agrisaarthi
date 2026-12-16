"""Pack what git does not hold into downloads of under 2 GB each (GitHub's limit for a release file):

    python tools/pack_data.py release/data     ->  release/data/agrisaarthi_data_1.tar, agrisaarthi_data_2.tar

Each part unpacks into the project folder and holds part of:
- data/images and data/manifest.csv: the dataset that training and evaluation read;
- data/plantvillage, data/splits.csv, data/field_splits.csv, data/other_crops, data/old_test_photos_base_version:
  the base version's photos and lists (some checks use them);
- models/runs/*.pt: the finished full-precision models the reports were measured on;
- test_photos: the demo photos;
- data/download_part_<k>_of_<n>.txt: shows that part k is unpacked (tools/windows/need_photos.bat looks for them).
Never: data/raw (18 GB of downloads), the history (data/agrisaarthi.db, data/photos), models/runs/*_last.pt.

The other computer unpacks them on its first start (tools/windows/setup.bat, start_mac.sh), from the project folder
or from Downloads. Tar, because about 97,000 photos unpack in minutes with it, while Windows' own unzip is slow with
that many files.

Windows also refuses paths over 260 characters, and some web photos have names of up to 240. Paths over 140 are
shortened in the download only, keeping the class part before "__" (the evaluation reads it), and the download's
data/manifest.csv matches. Same photos, labels and splits; only those 50 file names differ.
"""
import csv
import hashlib
import io
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PARTS = 2                 # tools/windows/need_photos.bat checks for this many parts
LIMIT = 1_900_000_000     # bytes per part; GitHub allows 2 GiB per release file
MAX = 140                 # longest path inside the project (data/plantvillage reaches 134)
FOLDERS = ["data/images", "data/plantvillage/raw", "data/other_crops", "data/old_test_photos_base_version",
           "test_photos"]
FILES = ["data/plantvillage/leaf-map.json", "data/plantvillage/README.md", "data/splits.csv", "data/field_splits.csv"]


def short_name(relative):
    """'data/images/plantdoc/<class>__<very long name>.jpg' -> '.../<class>__<first 40 characters>_<hash>.jpg'"""
    p = Path(relative)
    tag = hashlib.sha1(p.name.encode()).hexdigest()[:8]
    kind, sep, rest = p.stem.partition("__")
    stem = f"{kind}__{rest[:40]}_{tag}" if sep else f"{p.stem[:60]}_{tag}"
    new = (p.parent / (stem + p.suffix)).as_posix()
    assert len(new) <= MAX, new
    return new


def manifest(renamed):
    """data/manifest.csv with the shortened names (its paths are relative to data/images)."""
    images = "data/images/"
    new_of = {old[len(images):]: new[len(images):] for old, new in renamed.items() if old.startswith(images)}
    with open(ROOT / "data/manifest.csv", newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fields, rows = reader.fieldnames, list(reader)
    for r in rows:
        r["file"] = new_of.get(r["file"], r["file"])
    text = io.StringIO(newline="")
    writer = csv.DictWriter(text, fieldnames=fields)
    writer.writeheader()
    writer.writerows(rows)
    return text.getvalue().encode("utf-8")


def add(tar, name, data=None, file=None):
    info = tar.gettarinfo(file, arcname=name) if file else tarfile.TarInfo(name)
    if data is not None:
        info.size = len(data)
    info.uid = info.gid = 0
    info.uname = info.gname = ""
    info.mode = 0o644
    if file:
        with open(file, "rb") as f:
            tar.addfile(info, f)
    else:
        tar.addfile(info, io.BytesIO(data))


def main(out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    files = [f for folder in FOLDERS for f in (ROOT / folder).rglob("*") if f.is_file() and f.name != ".DS_Store"]
    files += [ROOT / f for f in FILES]
    files += [f for f in (ROOT / "models/runs").glob("*.pt") if not f.name.endswith("_last.pt")]
    renamed, items = {}, []
    for f in sorted(files):
        name = f.relative_to(ROOT).as_posix()
        if len(name) > MAX:
            renamed[name] = name = short_name(name)
        items.append((name, f, f.stat().st_size))
    items.insert(0, ("data/manifest.csv", None, len(manifest(renamed))))

    # Fill the parts in order; a tar adds a 512-byte header and rounds each file up to 512 bytes
    parts, size = [[]], 0
    for item in items:
        need = 2048 + -(-item[2] // 512) * 512
        if size + need > LIMIT:
            parts.append([])
            size = 0
        parts[-1].append(item)
        size += need
    assert len(parts) == PARTS, f"{len(parts)} parts: change PARTS here and in tools/windows/need_photos.bat"

    for k, part in enumerate(parts, 1):
        target = out / f"agrisaarthi_data_{k}.tar"
        with tarfile.open(target, "w", format=tarfile.PAX_FORMAT) as tar:
            add(tar, f"data/download_part_{k}_of_{PARTS}.txt", f"Part {k} of {PARTS} is unpacked.\n".encode())
            for name, file, _ in part:
                if file is None:
                    add(tar, name, manifest(renamed))
                else:
                    add(tar, name, file=file)
        assert target.stat().st_size < 2**31, target
        print(f"{target}: {len(part)} files, {target.stat().st_size / 1e9:.2f} GB")
    print(f"shortened {len(renamed)} long names (also in data/manifest.csv)")


if __name__ == "__main__":
    main(sys.argv[1])
