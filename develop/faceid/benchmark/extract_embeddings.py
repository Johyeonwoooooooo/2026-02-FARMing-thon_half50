"""Extract LFW embeddings with the EXISTING service pipeline (YuNet + SFace).

Reuses faceid.core.FaceEngine without modification:
  - YuNet detection (score>=0.80, input 320x320, top_k 5000, NMS 0.30)
  - largest face selection
  - SFace alignCrop + feature() -> 128-dim embedding
  - embeddings L2-normalized for fast cosine via dot product

Resumable: progress saved to develop/faceid/benchmark/cache every SAVE_EVERY images.

Usage:
  python develop/faceid/benchmark/extract_embeddings.py --limit 100     # sanity check first 100
  python develop/faceid/benchmark/extract_embeddings.py                 # full dataset
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from pathlib import Path

import cv2
import numpy as np

BENCH = Path(__file__).resolve().parent
sys.path.insert(0, str(BENCH))
sys.path.insert(0, str(BENCH.parent))

from paths import (  # noqa: E402
    CACHE_DIR, DATA_DIR, EMBEDDINGS_META, EMBEDDINGS_NPY, INDEX_CSV, ensure_dirs,
)
from faceid import FaceEngine, load_image  # noqa: E402

STATUS_NPY = CACHE_DIR / "embeddings_status.npy"
NOFACE_SCORE_NPY = CACHE_DIR / "embeddings_face_score.npy"
NFACES_NPY = CACHE_DIR / "embeddings_nfaces.npy"
TIME_NPY = CACHE_DIR / "embeddings_time_ms.npy"

# status codes
PENDING, OK, NO_FACE, ERROR = 0, 1, 2, 3

CONFIG = {
    "detector": "YuNet 2023mar (face_detection_yunet_2023mar.onnx)",
    "recognizer": "SFace 2021dec (face_recognition_sface_2021dec.onnx)",
    "det_input_size": [320, 320],
    "det_score_threshold": 0.80,
    "det_nms": 0.30,
    "det_top_k": 5000,
    "embedding_dim": 128,
    "selection": "largest face",
    "normalization": "L2",
    "match": "cosine",
    "engine_module": "faceid.core.FaceEngine (unchanged)",
}


def load_index() -> list[tuple[str, str]]:
    rows = []
    with open(INDEX_CSV, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            rows.append((r["image_path"], r["person_id"]))
    return rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="only process first N images (sanity check)")
    ap.add_argument("--save-every", type=int, default=500)
    ap.add_argument("--reset", action="store_true", help="ignore cache and start over")
    args = ap.parse_args()

    ensure_dirs()
    index = load_index()
    n_total = len(index)
    n_run = min(args.limit, n_total) if args.limit else n_total
    print(f"[init] index {n_total} images, processing {n_run}")

    # ---- load or initialize cache ----
    if args.reset:
        for p in (EMBEDDINGS_NPY, STATUS_NPY, EMBEDDINGS_META, NOFACE_SCORE_NPY, NFACES_NPY, TIME_NPY):
            if p.exists():
                p.unlink()

    if EMBEDDINGS_NPY.exists() and STATUS_NPY.exists() and EMBEDDINGS_NPY.with_name("embeddings_status.npy").exists():
        E = np.load(EMBEDDINGS_NPY)
        status = np.load(STATUS_NPY)
        score_arr = np.load(NOFACE_SCORE_NPY) if NOFACE_SCORE_NPY.exists() else np.zeros(n_total, np.float32)
        nfaces = np.load(NFACES_NPY) if NFACES_NPY.exists() else np.zeros(n_total, np.int8)
        tms = np.load(TIME_NPY) if TIME_NPY.exists() else np.zeros(n_total, np.float32)
        meta = json.loads(EMBEDDINGS_META.read_text(encoding="utf-8")) if EMBEDDINGS_META.exists() else {}
        if meta.get("config") != CONFIG or E.shape != (n_total, 128):
            print("[cache] incompatible cache, starting over")
            E = np.zeros((n_total, 128), np.float32)
            status = np.zeros(n_total, np.int8)
            score_arr = np.zeros(n_total, np.float32)
            nfaces = np.zeros(n_total, np.int8)
            tms = np.zeros(n_total, np.float32)
            meta = {}
        else:
            print(f"[cache] resuming: {int((status != PENDING).sum())} already processed")
    else:
        E = np.zeros((n_total, 128), np.float32)
        status = np.zeros(n_total, np.int8)
        score_arr = np.zeros(n_total, np.float32)
        nfaces = np.zeros(n_total, np.int8)
        tms = np.zeros(n_total, np.float32)
        meta = {"config": CONFIG, "created": time.strftime("%Y-%m-%d %H:%M:%S")}

    engine = FaceEngine()
    cv2.setNumThreads(max(1, cv2.getNumberOfCPUs()))

    t_start = time.time()
    run_time_before = float(tms[:n_run][status[:n_run] != PENDING].sum()) / 1000.0
    processed_this_run = 0
    last_save = 0

    for i in range(n_run):
        if status[i] != PENDING:
            continue
        t0 = time.perf_counter()
        try:
            img = load_image(DATA_DIR / index[i][0])
            faces = engine.detect(img)
            nfaces[i] = min(len(faces), 127)
            if not faces:
                status[i] = NO_FACE
                score_arr[i] = 0.0
            else:
                face = faces[0]
                score_arr[i] = face.score
                emb = engine.embed(img, face)
                E[i] = emb
                status[i] = OK
        except Exception as e:  # noqa: BLE001
            status[i] = ERROR
            print(f"[error] {index[i][0]}: {e}")
        tms[i] = (time.perf_counter() - t0) * 1000.0
        processed_this_run += 1

        if processed_this_run % 200 == 0:
            r = processed_this_run
            done_all = int((status[:n_run] != PENDING).sum())
            est = run_time_before + float(tms[:n_run][status[:n_run] != PENDING].sum()) / 1000.0
            rate = est / max(done_all, 1)
            remain = max(n_run - done_all, 0) * rate
            print(f"[progress] {done_all}/{n_run} ({done_all / n_run * 100:.1f}%)  "
                  f"elapsed {est:.0f}s  ETA {remain:.0f}s  rate {1 / max(rate, 1e-9):.1f} img/s", flush=True)

        if processed_this_run - last_save >= args.save_every:
            last_save = processed_this_run
            _save(E, status, score_arr, nfaces, tms, meta)

    _save(E, status, score_arr, nfaces, tms, meta)
    elapsed = time.time() - t_start

    sel = slice(0, n_run)
    s = status[sel]
    ok = int((s == OK).sum())
    nof = int((s == NO_FACE).sum())
    err = int((s == ERROR).sum())
    multi = int((nfaces[sel][s == OK] >= 2).sum())
    total_ms = float(tms[sel].sum())
    print("\n===== EMBEDDING SUMMARY =====")
    print(f"processed          : {n_run}")
    print(f"ok                 : {ok} ({ok / n_run * 100:.2f}%)")
    print(f"no face            : {nof} ({nof / n_run * 100:.2f}%)")
    print(f"error              : {err} ({err / n_run * 100:.2f}%)")
    print(f"multiple faces     : {multi} ({multi / n_run * 100:.2f}%)  [largest face used]")
    print(f"avg time / image   : {total_ms / n_run:.1f} ms  ({n_run / (total_ms / 1000):.1f} img/s)")
    print(f"total inference    : {total_ms / 1000:.1f} s  (wall this run {elapsed:.1f}s, {max(1, cv2.getNumberOfCPUs())} logical CPUs)")
    print(f"cache              : {EMBEDDINGS_NPY}")
    return 0


def _save(E, status, score_arr, nfaces, tms, meta) -> None:
    np.save(EMBEDDINGS_NPY, E)
    np.save(STATUS_NPY, status)
    np.save(NOFACE_SCORE_NPY, score_arr)
    np.save(NFACES_NPY, nfaces)
    np.save(TIME_NPY, tms)
    meta = dict(meta)
    meta["updated"] = time.strftime("%Y-%m-%d %H:%M:%S")
    meta["processed"] = int((status != PENDING).sum())
    EMBEDDINGS_META.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
