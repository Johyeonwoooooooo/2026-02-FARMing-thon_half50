"""Experiment E: robustness conditions + single vs multi-template enrollment.

Subset: up to 300 identities having >= 4 valid LFW images.
For each identity: first 3 valid images = enrollment templates (single = first 1,
multi = up to 3), 4th valid image = probe (verification image, separate from enrollment).

Probe transforms (artificial robustness conditions only, NOT real-world validation):
  original, webcam_like (320x240 + JPEG q70), lowres_64, jpeg_q40,
  dark_0.6, bright_1.3, blur_weak, flip

Template modes:
  single : score = max cosine(probe, template_1)
  multi  : score = max cosine(probe, template_1..3)   <- Gallery.match behavior

Thresholds evaluated: current 0.40 + calibrated thresholds from summary_thresholds.json.
A no-face detection on a probe counts as a rejection (FN) in FNMR; detection rate reported.
"""

from __future__ import annotations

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
    CACHE_DIR, DATA_DIR, INDEX_CSV, RESULTS_DIR, CURRENT_THRESHOLD, RANDOM_SEED,
    EMBEDDINGS_NPY, ensure_dirs,
)
from faceid import FaceEngine, load_image  # noqa: E402

STATUS_NPY = CACHE_DIR / "embeddings_status.npy"
N_PERSONS = 300

CONDITIONS = [
    "original", "webcam_like_320x240_jpeg70", "lowres_64", "jpeg_q40",
    "dark_0.6", "bright_1.3", "blur_weak", "flip",
]


def transform(img: np.ndarray, cond: str) -> np.ndarray:
    if cond == "original":
        return img
    if cond == "webcam_like_320x240_jpeg70":
        small = cv2.resize(img, (320, 240), interpolation=cv2.INTER_AREA)
        ok, buf = cv2.imencode(".jpg", small, [cv2.IMWRITE_JPEG_QUALITY, 70])
        return cv2.imdecode(buf, cv2.IMREAD_COLOR)
    if cond == "lowres_64":
        small = cv2.resize(img, (64, 64), interpolation=cv2.INTER_AREA)
        return cv2.resize(small, (img.shape[1], img.shape[0]), interpolation=cv2.INTER_LINEAR)
    if cond == "jpeg_q40":
        ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 40])
        return cv2.imdecode(buf, cv2.IMREAD_COLOR)
    if cond == "dark_0.6":
        return np.clip(img.astype(np.float32) * 0.6, 0, 255).astype(np.uint8)
    if cond == "bright_1.3":
        return np.clip(img.astype(np.float32) * 1.3, 0, 255).astype(np.uint8)
    if cond == "blur_weak":
        return cv2.GaussianBlur(img, (5, 5), 1.0)
    if cond == "flip":
        return cv2.flip(img, 1)
    raise ValueError(cond)


def main() -> int:
    ensure_dirs()
    t0 = time.time()
    rows = list(csv.DictReader(open(INDEX_CSV, encoding="utf-8")))
    status = np.load(STATUS_NPY)
    E = np.load(EMBEDDINGS_NPY).astype(np.float32)
    valid_row = np.load(CACHE_DIR / "valid_indices.npy")
    valid = np.where(status == 1)[0]
    V = E[valid]
    V /= np.maximum(np.linalg.norm(V, axis=1, keepdims=True), 1e-12)
    persons_valid = np.array([rows[i]["person_id"] for i in valid])

    # group valid embedding indices per person
    groups: dict[str, list[int]] = {}
    for k, p in enumerate(persons_valid):
        groups.setdefault(p, []).append(k)

    eligible = sorted([p for p, g in groups.items() if len(g) >= 4])
    rng = np.random.default_rng(RANDOM_SEED)
    if len(eligible) > N_PERSONS:
        sel = sorted(rng.choice(len(eligible), size=N_PERSONS, replace=False).tolist())
        persons = [eligible[i] for i in sel]
    else:
        persons = eligible
    print(f"[subset] eligible identities (>=4 valid images): {len(eligible)}  selected: {len(persons)}")

    # per-person: enroll emb indices (first up to 3), probe image row
    enroll_emb_idx = {}
    probe_row = {}
    for p in persons:
        g = sorted(groups[p])
        enroll_emb_idx[p] = g[:3]
        probe_valid_idx = g[3]
        probe_row[p] = int(valid_row[valid[probe_valid_idx]])
        assert persons_valid[probe_valid_idx] == p

    # check probe images are not among enrollment images
    for p in persons:
        enr_rows = {int(valid_row[valid[g]]) for g in enroll_emb_idx[p]}
        assert probe_row[p] not in enr_rows

    # calibrated thresholds
    thr = {"current_0.40": CURRENT_THRESHOLD}
    st_file = RESULTS_DIR / "summary_thresholds.json"
    if st_file.exists():
        st = json.loads(st_file.read_text(encoding="utf-8"))
        rec = st.get("calibration", {}).get("t_fmr_0.01pct")
        cons = st.get("calibration", {}).get("t_fmr_0.001pct")
        if rec is not None:
            thr[f"calibrated_{rec:.4f}"] = float(rec)
        if cons is not None and cons != rec:
            thr[f"conservative_{cons:.4f}"] = float(cons)
    print("[thresholds]", thr)

    # enrollment matrices
    P = len(persons)
    single_tmpl = np.stack([V[enroll_emb_idx[p][0]] for p in persons])          # (P,128)
    multi_tmpl = [V[enroll_emb_idx[p]] for p in persons]                         # list of (k,128)

    engine = FaceEngine()
    results = []
    raw_store = {}

    for cond in CONDITIONS:
        probe_embs = []
        detected = 0
        for p in persons:
            img = load_image(DATA_DIR / rows[probe_row[p]]["image_path"])
            img_t = transform(img, cond)
            emb, face = engine.embed_image(img_t)
            if emb is None:
                probe_embs.append(None)
                continue
            e = emb.astype(np.float32)
            e /= max(float(np.linalg.norm(e)), 1e-12)
            probe_embs.append(e)
            detected += 1

        n = len(persons)
        has = np.array([e is not None for e in probe_embs])
        Q = np.stack([e if e is not None else np.zeros(128, np.float32) for e in probe_embs])  # (P,128)

        # genuine scores
        gen_single = np.array([float(Q[i] @ single_tmpl[i]) if has[i] else -1.0 for i in range(n)], np.float32)
        gen_multi = np.array([float(np.max(Q[i] @ multi_tmpl[i].T)) if has[i] else -1.0 for i in range(n)], np.float32)

        # impostor scores: probe i vs all other persons' templates
        S_single = Q @ single_tmpl.T   # (P,P)
        np.fill_diagonal(S_single, -2.0)
        imp_single = S_single[has][:, :][~np.eye(n, dtype=bool)[has]]
        # multi-template: max over other persons' templates
        imp_multi_parts = []
        for i in range(n):
            if not has[i]:
                continue
            parts = []
            for j in range(n):
                if i == j:
                    continue
                parts.append(float(np.max(multi_tmpl[j] @ Q[i])))
            imp_multi_parts.append(parts)
        imp_multi = np.asarray(imp_multi_parts, dtype=np.float32).ravel()

        imp_single = imp_single.astype(np.float32)
        raw_store[cond] = {
            "n_probes": n, "detected": int(detected),
            "gen_single": gen_single.tolist(), "gen_multi": gen_multi.tolist(),
        }

        for mode, gen, imp in (("single", gen_single, imp_single), ("multi_up_to_3", gen_multi, imp_multi)):
            for tname, t in thr.items():
                fnmr = float((gen < t).mean())
                fmr = float((imp >= t).mean())
                fp = int((imp >= t).sum())
                results.append({
                    "condition": cond, "template_mode": mode, "threshold_name": tname, "threshold": t,
                    "n_probes": n, "detected": int(detected), "detection_rate": detected / n,
                    "genuine_mean": float(gen[has].mean()) if has.any() else None,
                    "genuine_median": float(np.median(gen[has])) if has.any() else None,
                    "impostor_mean": float(imp.mean()),
                    "impostor_p99.9": float(np.percentile(imp, 99.9)),
                    "impostor_max": float(imp.max()),
                    "FNMR": fnmr, "TAR": 1 - fnmr, "FMR": fmr, "FP": fp, "impostor_pairs": int(len(imp)),
                })
        print(f"[{cond}] detected {detected}/{n}; single: gen_mean={gen_single[has].mean():.3f} "
              f"FMR@0.40={results[-len(thr)*2]['FMR']:.5f}  multi: gen_mean={gen_multi[has].mean():.3f} "
              f"FMR@0.40={results[-len(thr)]['FMR']:.5f}", flush=True)

    # write CSV
    keys = list(results[0].keys())
    with open(RESULTS_DIR / "robustness_results.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        for r in results:
            w.writerow({k: (f"{v:.6f}" if isinstance(v, float) else v) for k, v in r.items()})

    summary = {
        "subset": {"eligible_identities_ge4": len(eligible), "selected": len(persons), "seed": RANDOM_SEED,
                   "enrollment": "first 3 valid images (single = first 1)", "probe": "4th valid image",
                   "probe_disjoint_from_enrollment": True},
        "conditions": CONDITIONS,
        "thresholds": thr,
        "note": "Artificial transforms on LFW still images; robustness stress test only, not real-world validation.",
        "timing_seconds": time.time() - t0,
    }
    (RESULTS_DIR / "summary_robustness.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    with open(CACHE_DIR / "robustness_raw.json", "w", encoding="utf-8") as f:
        json.dump(raw_store, f)
    print(f"[done] {time.time() - t0:.1f}s -> {RESULTS_DIR / 'robustness_results.csv'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
