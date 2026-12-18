"""Shared paths and constants for the face verification benchmark."""

from __future__ import annotations

import os
from pathlib import Path

BENCH_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BENCH_DIR.parent

DATA_DIR = BENCH_DIR / "data"
CACHE_DIR = BENCH_DIR / "cache"
RESULTS_DIR = BENCH_DIR / "results"
FIGURES_DIR = BENCH_DIR / "figures"

LFW_DIR = DATA_DIR / "lfw"
LFW_ARCHIVE = DATA_DIR / "lfw.tgz"
INDEX_CSV = DATA_DIR / "index.csv"          # image_path, person_id (anonymized), image_no
PERSON_MAP_CSV = DATA_DIR / "person_map.csv"  # anon id -> original folder name (kept in data/, not in results)

EMBEDDINGS_NPY = CACHE_DIR / "embeddings.npy"        # (N, 128) float32, L2-normalized
EMBEDDINGS_META = CACHE_DIR / "embeddings_meta.json"  # status per image + timing + config

# Baseline threshold evaluated in this benchmark (applied service default is 0.43)
CURRENT_THRESHOLD = 0.40

# Threshold grid for experiment B
THRESHOLD_GRID = [
    0.20, 0.25, 0.30, 0.35, 0.363, 0.40, 0.45,
    0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80,
]

# NIST SP 800-63A-4 1:1 comparison targets referenced by the assignment
TARGET_FMR = 1e-4    # 0.01 %
TARGET_FNMR = 1e-2   # 1 %

RANDOM_SEED = 42


def ensure_dirs() -> None:
    for d in (DATA_DIR, CACHE_DIR, RESULTS_DIR, FIGURES_DIR):
        d.mkdir(parents=True, exist_ok=True)


def rel_to_project(p: Path) -> str:
    try:
        return str(Path(p).resolve().relative_to(PROJECT_ROOT)).replace("\\", "/")
    except ValueError:
        return str(p)
