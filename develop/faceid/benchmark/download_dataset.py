"""Download and verify LFW (Labeled Faces in the Wild) dataset.

Source : https://ndownloader.figshare.com/files/5976018  (sklearn fetch_lfw_people mirror)
Checksum: SHA256 from scikit-learn sklearn/datasets/_lfw.py (ARCHIVE)
Usage  : python develop/faceid/benchmark/download_dataset.py
"""

from __future__ import annotations

import csv
import hashlib
import shutil
import sys
import tarfile
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from paths import DATA_DIR, INDEX_CSV, LFW_ARCHIVE, LFW_DIR, PERSON_MAP_CSV, ensure_dirs  # noqa: E402

URL = "https://ndownloader.figshare.com/files/5976018"
FILENAME = "lfw.tgz"
SHA256 = "055f7d9c632d7370e6fb4afc7468d40f970c34a80d4c6f50ffec63f5a8d536c0"
EXPECTED_PEOPLE = 5749
EXPECTED_IMAGES = 13233


def sha256_file(path: Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def download(url: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_suffix(dest.suffix + ".part")
    have = part.stat().st_size if part.exists() else 0
    headers = {"User-Agent": "Mozilla/5.0 (benchmark downloader)"}
    if have:
        headers["Range"] = f"bytes={have}-"
    req = urllib.request.Request(url, headers=headers)
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            status = getattr(resp, "status", 200)
            total = int(resp.headers.get("Content-Length", 0)) + (have if status == 206 else 0)
            if status == 206:
                mode = "ab"
            else:
                mode, have = "wb", 0
                total = int(resp.headers.get("Content-Length", 0))
            print(f"[download] HTTP {status}  total={total / 1e6:.1f} MB  resuming from {have / 1e6:.1f} MB")
            done = have
            last = time.time()
            with open(part, mode) as f:
                while True:
                    chunk = resp.read(1 << 20)
                    if not chunk:
                        break
                    f.write(chunk)
                    done += len(chunk)
                    if time.time() - last > 3:
                        last = time.time()
                        pct = (done / total * 100) if total else 0
                        spd = done / max(time.time() - t0, 1e-6) / 1e6
                        print(f"[download] {done / 1e6:7.1f} / {total / 1e6:.1f} MB ({pct:5.1f}%)  {spd:5.1f} MB/s", flush=True)
    except Exception as e:  # noqa: BLE001
        print(f"[download] FAILED: {e}")
        raise
    part.replace(dest)
    print(f"[download] saved {dest} ({dest.stat().st_size / 1e6:.1f} MB) in {time.time() - t0:.1f}s")


def safe_extract(archive: Path, target: Path) -> None:
    target.mkdir(parents=True, exist_ok=True)
    target_resolved = target.resolve()
    with tarfile.open(archive, "r:gz") as tf:
        members = tf.getmembers()
        print(f"[extract] {len(members)} members")
        for m in members:
            if m.issym() or m.islnk():
                raise RuntimeError(f"Refusing symlink/hardlink in archive: {m.name}")
            dest = (target / m.name).resolve()
            if not str(dest).startswith(str(target_resolved)):
                raise RuntimeError(f"Unsafe path in archive: {m.name}")
        # Python 3.12+ supports extraction filters; 'data' blocks traversal & special files
        try:
            tf.extractall(target, filter="data")
        except TypeError:
            tf.extractall(target)


def validate_and_index() -> None:
    # LFW layout: <root>/lfw/<Person_Name>/<Person_Name>_0001.jpg
    roots = [p for p in LFW_DIR.iterdir() if p.is_dir()]
    if len(roots) == 1 and roots[0].name.lower() == "lfw":
        lfw_root = roots[0]
    else:
        lfw_root = LFW_DIR

    people = sorted([p.name for p in lfw_root.iterdir() if p.is_dir()], key=str.lower)
    images = []
    for person in people:
        for img in sorted((lfw_root / person).glob("*.jpg")):
            images.append((person, img))

    print(f"[verify] people={len(people)}  images={len(images)}")
    if len(people) != EXPECTED_PEOPLE or len(images) != EXPECTED_IMAGES:
        print(f"[verify] WARNING expected {EXPECTED_PEOPLE} people / {EXPECTED_IMAGES} images")

    counts = {}
    for name, _ in images:
        counts[name] = counts.get(name, 0) + 1
    n_multi = sum(1 for c in counts.values() if c >= 2)
    print(f"[verify] people with >=2 images: {n_multi}  with 1 image: {len(people) - n_multi}")

    # Anonymized IDs P0001.. sorted by folder name
    anon = {name: f"P{i + 1:04d}" for i, name in enumerate(people)}
    per_count: dict[str, int] = {}
    with open(INDEX_CSV, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["image_path", "person_id", "image_no"])
        for name, img in images:
            per_count[name] = per_count.get(name, 0) + 1
            w.writerow([str(img.relative_to(DATA_DIR)).replace("\\", "/"), anon[name], per_count[name]])
    with open(PERSON_MAP_CSV, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["person_id", "original_folder", "n_images"])
        for name in people:
            w.writerow([anon[name], name, counts[name]])
    print(f"[verify] index written: {INDEX_CSV} ({len(images)} rows)")


def main() -> int:
    ensure_dirs()
    t0 = time.time()
    need_download = True
    if LFW_ARCHIVE.exists():
        print("[check] archive exists, verifying checksum...")
        if sha256_file(LFW_ARCHIVE) == SHA256:
            need_download = False
        else:
            print("[check] checksum mismatch, re-downloading")
            LFW_ARCHIVE.unlink()

    if need_download:
        download(URL, LFW_ARCHIVE)
        got = sha256_file(LFW_ARCHIVE)
        print(f"[verify] sha256 {got}")
        if got.lower() != SHA256.lower():
            print("[verify] CHECKSUM MISMATCH! expected", SHA256)
            return 1
        print("[verify] archive checksum OK")

    # Already extracted? (lfw/lfw exists with content)
    marker = LFW_DIR / ".extracted_ok"
    if not marker.exists():
        if LFW_DIR.exists():
            shutil.rmtree(LFW_DIR)
        safe_extract(LFW_ARCHIVE, LFW_DIR)
        marker.write_text("ok", encoding="utf-8")
        print(f"[extract] done in {time.time() - t0:.1f}s")
    else:
        print("[extract] already extracted, skipping")

    validate_and_index()
    print(f"[done] total {time.time() - t0:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
