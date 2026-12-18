"""Experiments A (current threshold), B (threshold sweep), D (hard negatives) on LFW.

Inputs : develop/faceid/benchmark/cache/embeddings*.npy (from extract_embeddings.py)
Outputs: develop/faceid/benchmark/results/*.csv|json|npy, develop/faceid/benchmark/cache/scores_*.npy

- Genuine pairs : all unordered pairs of valid embeddings of the same identity.
- Impostor A-1 : one fixed-seed representative per identity, all unordered identity pairs.
- Impostor A-2 : ALL unordered pairs of valid embeddings from different identities.

Cosine similarity = dot(L2-normalized embeddings). Verified against OpenCV
FaceRecognizerSF cosine match before use.
"""

from __future__ import annotations

import csv
import heapq
import json
import sys
import time
from pathlib import Path

import numpy as np

BENCH = Path(__file__).resolve().parent
sys.path.insert(0, str(BENCH))
sys.path.insert(0, str(BENCH.parent))

from paths import (  # noqa: E402
    CACHE_DIR, INDEX_CSV, RESULTS_DIR, THRESHOLD_GRID, CURRENT_THRESHOLD,
    TARGET_FMR, TARGET_FNMR, RANDOM_SEED, EMBEDDINGS_NPY, ensure_dirs,
)

STATUS_NPY = CACHE_DIR / "embeddings_status.npy"
HIST_LO, HIST_HI, NBINS = -1.0, 1.0, 20000            # bin width 1e-4
HIST_EDGES = np.linspace(HIST_LO, HIST_HI, NBINS + 1, dtype=np.float64)
FINE_GRID = np.round(np.arange(0.20, 0.8001, 0.001), 4)
KEY_THRESHOLDS = [0.4, 0.414, 0.42, 0.4201, 0.425, 0.429, 0.43, 0.4892, 0.5]
TOP_K = 100
DETAIL_BLOCK = 512


# --------------------------------------------------------------------------------------
# loading / helpers
# --------------------------------------------------------------------------------------
def load_data():
    rows = list(csv.DictReader(open(INDEX_CSV, encoding="utf-8")))
    status = np.load(STATUS_NPY)
    E = np.load(EMBEDDINGS_NPY)
    valid = np.where(status == 1)[0]
    V = E[valid].astype(np.float32, copy=True)
    norms = np.linalg.norm(V, axis=1, keepdims=True)
    V = V / np.maximum(norms, 1e-12)
    persons_all = np.array([r["person_id"] for r in rows])
    persons_valid = persons_all[valid]
    uniq, inv = np.unique(persons_valid, return_inverse=True)
    return rows, valid, V.astype(np.float32), persons_all, uniq, inv.astype(np.int32)


def verify_cosine_equivalence(E, valid, V, n_pairs=150, seed=42):
    """Check normalized dot product equals OpenCV FaceRecognizerSF cosine match."""
    from faceid import FaceEngine
    eng = FaceEngine()
    rng = np.random.default_rng(seed)
    idx = rng.choice(len(valid), size=(n_pairs, 2))
    diffs = []
    for a, b in idx:
        if a == b:
            continue
        s_cv = eng.similarity(E[valid[a]], E[valid[b]])
        s_np = float(V[a] @ V[b])
        diffs.append(abs(s_cv - s_np))
    return float(max(diffs)), float(np.mean(diffs))


def scores_to_bin_idx(s: np.ndarray) -> np.ndarray:
    idx = ((s.astype(np.float64) - HIST_LO) / (HIST_HI - HIST_LO) * NBINS).astype(np.int64)
    return np.clip(idx, 0, NBINS - 1)


def count_ge_from_hist(hist: np.ndarray, t: float) -> int:
    """Count of scores >= t using histogram bins (bin resolution 1e-4)."""
    # bin b covers [edges[b], edges[b+1]); scores >= t are bins b where edges[b+1] > t
    b = int(np.searchsorted(HIST_EDGES, t, side="left"))
    return int(hist[b:].sum())


def quantile_from_hist(hist: np.ndarray, q: float) -> float:
    """Smallest score s with P(score <= s) >= q (approx, bin midpoints)."""
    cdf = np.cumsum(hist).astype(np.float64) / hist.sum()
    b = int(np.searchsorted(cdf, q, side="left"))
    b = min(b, NBINS - 1)
    return float((HIST_EDGES[b] + HIST_EDGES[b + 1]) / 2)


def compute_genuine(V, inv):
    """All same-identity unordered pairs. Returns scores, pair_i, pair_j, per-person stats."""
    groups: dict[int, list[int]] = {}
    for i, p in enumerate(inv):
        groups.setdefault(int(p), []).append(i)
    scores_parts, pi_parts, pj_parts = [], [], []
    per_person = []
    for p in sorted(groups):
        idxs = np.array(groups[p], dtype=np.int64)
        if len(idxs) < 2:
            per_person.append({"p": p, "n": len(idxs), "pairs": 0, "mean": None, "min": None, "max": None})
            continue
        blk = V[idxs]
        S = blk @ blk.T
        iu = np.triu_indices(len(idxs), k=1)
        sc = S[iu]
        scores_parts.append(sc.astype(np.float32))
        pi_parts.append(idxs[iu[0]])
        pj_parts.append(idxs[iu[1]])
        per_person.append({"p": p, "n": len(idxs), "pairs": len(sc), "mean": float(sc.mean()),
                           "min": float(sc.min()), "max": float(sc.max())})
    scores = np.concatenate(scores_parts) if scores_parts else np.zeros(0, np.float32)
    pi = np.concatenate(pi_parts) if pi_parts else np.zeros(0, np.int64)
    pj = np.concatenate(pj_parts) if pj_parts else np.zeros(0, np.int64)
    return scores, pi, pj, per_person, groups


def representative_indices(groups, unique_persons, seed=RANDOM_SEED):
    """Fixed-seed representative valid embedding index for every identity."""
    rng = np.random.default_rng(seed)
    reps = np.empty(len(unique_persons), dtype=np.int64)
    for k in range(len(unique_persons)):
        idxs = np.array(sorted(groups[k]), dtype=np.int64)
        reps[k] = int(rng.choice(idxs))
    return reps


def a1_impostor_scores(V, reps, block=DETAIL_BLOCK):
    R = V[reps]
    P = len(reps)
    chunks = []
    for i in range(0, P, block):
        S = R[i:i + block] @ R.T
        for r in range(S.shape[0]):
            gi = i + r
            if gi + 1 < P:
                chunks.append(S[r, gi + 1:].astype(np.float32))
    return np.concatenate(chunks)


def a2_impostor_stats(V, inv, thresholds_exact, top_k=TOP_K, block=256):
    """All unordered cross-identity image pairs, blockwise.

    Returns dict with histogram, exact counts per threshold, sum/sumsq, max,
    top-k pairs, total count, unique identities involved in top-k.
    """
    M = len(V)
    hist = np.zeros(NBINS, dtype=np.int64)
    exact_counts = np.zeros(len(thresholds_exact), dtype=np.int64)
    t_arr = np.asarray(thresholds_exact, dtype=np.float32)
    total = 0
    s1 = 0.0
    s2 = 0.0
    smax = -1.0
    top_heap: list[tuple[float, int, int]] = []  # min-heap of size top_k
    top_floor = -1.0
    cand_i, cand_j, cand_s = [], [], []
    t0 = time.time()

    for i in range(0, M, block):
        S = V[i:i + block] @ V.T  # (b, M)
        for r in range(S.shape[0]):
            gi = i + r
            start = gi + 1
            if start >= M:
                continue
            row = S[r, start:]
            same = inv[start:] == inv[gi]
            if same.all():
                continue
            row = row.copy()
            row[same] = -2.0  # exclude same-identity and self
            valid = ~same
            vals = row[valid]
            if vals.size == 0:
                continue
            total += int(vals.size)
            s1 += float(vals.sum(dtype=np.float64))
            s2 += float(np.square(vals, dtype=np.float64).sum())
            mx = float(vals.max())
            if mx > smax:
                smax = mx
            # exact counts per grid threshold
            for k, t in enumerate(t_arr):
                exact_counts[k] += int((vals >= t).sum())
            # histogram
            idx = ((vals.astype(np.float64) - HIST_LO) / (HIST_HI - HIST_LO) * NBINS).astype(np.int64)
            idx = np.clip(idx, 0, NBINS - 1)
            hist += np.bincount(idx, minlength=NBINS)
            # top-k candidates: keep values above running floor
            hi = vals[vals > top_floor]
            if hi.size:
                cols = np.nonzero(valid & (row > top_floor))[0] + start
                for v, c in zip(hi.tolist(), cols.tolist()):
                    if len(top_heap) < top_k:
                        heapq.heappush(top_heap, (v, gi, int(c)))
                        if len(top_heap) == top_k:
                            top_floor = top_heap[0][0]
                    elif v > top_heap[0][0]:
                        heapq.heapreplace(top_heap, (v, gi, int(c)))
                        top_floor = top_heap[0][0]
        if (i // block) % 8 == 0:
            print(f"  [A-2] rows {min(i + block, M)}/{M}  pairs={total:,}  elapsed {time.time() - t0:.0f}s", flush=True)

    top_sorted = sorted(top_heap, key=lambda x: -x[0])
    return {
        "hist": hist, "exact_counts": exact_counts, "total": total,
        "sum": s1, "sumsq": s2, "max": smax, "top_pairs": top_sorted,
        "elapsed": time.time() - t0,
    }


def roc_auc_from_hist(gen_scores: np.ndarray, imp_hist: np.ndarray) -> float:
    g_hist = np.histogram(gen_scores, bins=HIST_EDGES)[0].astype(np.float64)
    i_hist = imp_hist.astype(np.float64)
    below = np.concatenate([[0.0], np.cumsum(i_hist)[:-1]])
    auc = np.sum(g_hist * (below + 0.5 * i_hist)) / (g_hist.sum() * i_hist.sum())
    return float(auc)


def eer_from_curves(thresholds, fmr, fnmr):
    """EER: crossing point of FMR(t) and FNMR(t)."""
    diff = np.asarray(fmr) - np.asarray(fnmr)
    # FMR increases as t decreases; as t increases, FMR decreases and FNMR increases
    for k in range(len(thresholds) - 1):
        if diff[k] >= 0 and diff[k + 1] <= 0:
            denom = diff[k] - diff[k + 1]
            a = diff[k] / denom if denom > 0 else 0.5
            eer = fmr[k] + a * (fmr[k + 1] - fmr[k])
            t_eer = thresholds[k] + a * (thresholds[k + 1] - thresholds[k])
            return float(eer), float(t_eer)
    return None, None


def main() -> int:
    ensure_dirs()
    t_start = time.time()
    print("[1] loading embeddings ...")
    rows, valid, V, persons_all, uniq, inv = load_data()
    n_valid = len(valid)
    print(f"    valid embeddings: {n_valid} / {len(rows)}  identities: {len(uniq)}")

    # ---- verify matrix cosine equals OpenCV cosine ----
    max_diff, mean_diff = verify_cosine_equivalence(np.load(EMBEDDINGS_NPY), valid, V)
    print(f"[verify] max |cosine_opencv - dot(L2)| over 150 pairs = {max_diff:.2e} (mean {mean_diff:.2e})")
    if max_diff > 1e-4:
        print("[verify] WARNING: cosine mismatch too large, aborting")
        return 1

    # ---- genuine pairs ----
    print("[2] genuine pairs (Experiment A) ...")
    t0 = time.time()
    gen_scores, g_i, g_j, per_person, groups = compute_genuine(V, inv)
    n_gen = len(gen_scores)
    n_gen_persons = sum(1 for x in per_person if x["pairs"] > 0)
    print(f"    genuine pairs: {n_gen:,}  people with >=2 valid images: {n_gen_persons}  ({time.time() - t0:.1f}s)")

    # per-person genuine summary CSV
    person_fnmrs = []
    with open(RESULTS_DIR / "genuine_per_person.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["person_id", "n_valid_images", "n_genuine_pairs", "mean_sim", "min_sim", "max_sim",
                    "fnmr_at_current"])
        for x in per_person:
            if x["pairs"] == 0:
                w.writerow([uniq[x["p"]], x["n"], 0, "", "", "", ""])
            else:
                idxs = np.array(groups[x["p"]], dtype=np.int64)
                # recompute per person fn at current threshold
                blk = V[idxs]
                sc = (blk @ blk.T)[np.triu_indices(len(idxs), 1)]
                fnmr = float((sc < CURRENT_THRESHOLD).mean())
                person_fnmrs.append(fnmr)
                w.writerow([uniq[x["p"]], x["n"], x["pairs"], f"{x['mean']:.6f}", f"{x['min']:.6f}",
                            f"{x['max']:.6f}", f"{fnmr:.6f}"])

    # macro (identity-averaged) genuine stats
    person_means = np.array([x["mean"] for x in per_person if x["pairs"] > 0], dtype=np.float64)
    person_weights = np.array([x["pairs"] for x in per_person if x["pairs"] > 0], dtype=np.float64)
    print(f"    genuine mean(pair-weighted)={gen_scores.mean():.4f}  mean(person-macro)={person_means.mean():.4f}")

    # ---- impostor A-1 ----
    print("[3] impostor A-1 (one representative per identity) ...")
    t0 = time.time()
    reps = representative_indices(groups, uniq)
    imp1 = a1_impostor_scores(V, reps)
    n_imp1 = len(imp1)
    print(f"    A-1 pairs: {n_imp1:,}  max={imp1.max():.4f}  mean={imp1.mean():.4f}  ({time.time() - t0:.1f}s)")
    hist1 = np.histogram(imp1, bins=HIST_EDGES)[0].astype(np.int64)

    np.save(CACHE_DIR / "scores_A1.npy", imp1)
    np.save(CACHE_DIR / "genuine_scores.npy", gen_scores)
    # also place the genuine-score array in results as a deliverable
    np.save(RESULTS_DIR / "genuine_scores.npy", gen_scores)
    np.save(CACHE_DIR / "genuine_pair_i.npy", g_i)
    np.save(CACHE_DIR / "genuine_pair_j.npy", g_j)
    np.save(CACHE_DIR / "representatives.npy", reps)
    np.save(CACHE_DIR / "valid_indices.npy", valid)

    # ---- impostor A-2: all cross-identity image pairs ----
    print("[4] impostor A-2 (ALL cross-identity image pairs) ...")
    a2_thresholds = list(dict.fromkeys([round(float(x), 4) for x in list(THRESHOLD_GRID) + KEY_THRESHOLDS]))
    a2 = a2_impostor_stats(V, inv, a2_thresholds)
    a2_exact = {round(float(t), 4): int(c) for t, c in zip(a2_thresholds, a2["exact_counts"])}
    n_imp2 = a2["total"]
    print(f"    A-2 pairs: {n_imp2:,}  max={a2['max']:.4f}  elapsed {a2['elapsed']:.0f}s")
    np.save(CACHE_DIR / "impostor_hist_A2.npy", a2["hist"])

    # single compressed artifact with A-1 scores (float16) + A-2 histogram
    np.savez_compressed(
        RESULTS_DIR / "impostor_scores.npz",
        A1_scores_f16=imp1.astype(np.float16),
        A2_hist_counts=a2["hist"].astype(np.int64),
        A2_hist_edges=HIST_EDGES.astype(np.float64),
    )

    # ---- Experiment B: threshold sweep ----
    print("[5] threshold sweep (Experiment B) ...")
    imp_sorted = np.sort(imp1)  # ascending, for exact counts

    def imp_count_ge_array(t):
        # exact counts of A-1 scores >= t
        return len(imp_sorted) - np.searchsorted(imp_sorted, t, side="left")

    # grid metrics table
    rows_out = []
    for t in THRESHOLD_GRID:
        tp = int((gen_scores >= t).sum())
        fn = n_gen - tp
        fp = int(len(imp_sorted) - np.searchsorted(imp_sorted, t, side="left"))
        tn = len(imp_sorted) - fp
        fmr = fp / len(imp_sorted)
        fnmr = fn / max(n_gen, 1)
        tar = tp / max(n_gen, 1)
        tnr = tn / len(imp_sorted)
        bal = 0.5 * (tar + tnr)
        rows_out.append({
            "threshold": t, "genuine_pairs": n_gen, "impostor_pairs": len(imp_sorted),
            "TP": tp, "TN": tn, "FP": fp, "FN": fn,
            "FMR": fmr, "FNMR": fnmr, "TAR": tar, "TNR": tnr, "balanced_accuracy": bal,
        })

    # fine sweep (0.001 step) on A-1 + genuine
    fine_fmr, fine_fnmr, fine_tar = [], [], []
    for t in FINE_GRID:
        tp = int((gen_scores >= t).sum())
        fp = int(len(imp_sorted) - np.searchsorted(imp_sorted, t, side="left"))
        fine_tar.append(tp / len(gen_scores))
        fine_fnmr.append(1 - tp / len(gen_scores))
        fine_fmr.append(fp / len(imp_sorted))

    # fine sweep on A-2 histogram (for the all-pairs distribution)
    a2_fmr = np.array([count_ge_from_hist(a2["hist"], float(t)) / n_imp2 for t in FINE_GRID])
    auc1 = roc_auc_from_hist(gen_scores, hist1)
    auc2 = roc_auc_from_hist(gen_scores, a2["hist"])
    eer1, t_eer1 = eer_from_curves(FINE_GRID, fine_fmr, fine_fnmr)
    eer2, t_eer2 = eer_from_curves(FINE_GRID, a2_fmr, fine_fnmr)

    def tar_at_fmr(fmr_target, fmr_curve, fnmr_curve):
        # smallest threshold with FMR <= target -> TAR there
        ok = np.where(np.array(fmr_curve) <= fmr_target)[0]
        if len(ok) == 0:
            return None, None
        k = ok[0]
        return float(1 - fnmr_curve[k]), float(FINE_GRID[k])

    tar01, t01 = tar_at_fmr(0.001, fine_fmr, fine_fnmr)
    tar001, t001 = tar_at_fmr(0.0001, fine_fmr, fine_fnmr)
    tar0001, t0001 = tar_at_fmr(0.00001, fine_fmr, fine_fnmr)
    tar01_b, t01_b = tar_at_fmr(0.001, a2_fmr, fine_fnmr)
    tar001_b, t001_b = tar_at_fmr(0.0001, a2_fmr, fine_fnmr)
    tar0001_b, t0001_b = tar_at_fmr(0.00001, a2_fmr, fine_fnmr)

    with open(RESULTS_DIR / "threshold_metrics.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows_out[0].keys()))
        w.writeheader()
        for r in rows_out:
            w.writerow({k: (f"{v:.8f}" if isinstance(v, float) else v) for k, v in r.items()})

    # current threshold row
    cur_row = [r for r in rows_out if abs(r["threshold"] - CURRENT_THRESHOLD) < 1e-9][0]

    # ---- Experiment D: hard negatives / hardest positives ----
    print("[6] Experiment D: hard negative pairs ...")
    top_pairs = a2["top_pairs"]
    uniq_list = list(uniq)
    hard_rows = []
    top_ident_pairs = {}
    for rank, (score, gi, gj) in enumerate(top_pairs, 1):
        pi = uniq_list[inv[gi]]
        pj = uniq_list[inv[gj]]
        hard_rows.append({"type": "hard_negative", "rank": rank, "score": f"{score:.6f}",
                          "person_a": pi, "person_b": pj})
        for p in (pi, pj):
            top_ident_pairs[p] = top_ident_pairs.get(p, 0) + 1

    # bottom genuine pairs (lowest similarities)
    order = np.argsort(gen_scores)
    bottom_idx = order[:TOP_K]
    rows_all = rows
    for rank, k in enumerate(bottom_idx, 1):
        ia = int(valid[int(g_i[k])])
        ib = int(valid[int(g_j[k])])
        hard_rows.append({"type": "hard_positive", "rank": rank, "score": f"{float(gen_scores[k]):.6f}",
                          "person_a": rows_all[ia]["person_id"], "person_b": rows_all[ib]["person_id"]})

    with open(RESULTS_DIR / "hard_negative_pairs.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["type", "rank", "score", "person_a", "person_b"])
        w.writeheader()
        w.writerows(hard_rows)

    # stats of impostor A-2 (percentiles from histogram)
    def imp2_stats():
        tot = a2["total"]
        mean = a2["sum"] / tot
        var = a2["sumsq"] / tot - mean ** 2
        pct = {f"p{q}": quantile_from_hist(a2["hist"], q / 100.0) for q in (50, 90, 95, 99, 99.9, 99.99)}
        gt_cur = int(a2_exact[round(float(CURRENT_THRESHOLD), 4)])
        return {"count": int(tot), "mean": mean, "std": float(np.sqrt(max(var, 0))),
                "max": float(a2["max"]), "percentiles": pct, "count_ge_current": gt_cur,
                "fmr_current": gt_cur / tot}

    imp2 = imp2_stats()

    # sensitivity table at deployment-relevant thresholds (exact counts, A-1 + A-2)
    sensitivity = []
    for t in KEY_THRESHOLDS:
        tr = round(float(t), 4)
        a1_fp = int(len(imp_sorted) - np.searchsorted(imp_sorted, tr, side="left"))
        a2_fp = int(a2_exact[tr])
        fn = int((gen_scores < tr).sum())
        sensitivity.append({
            "threshold": tr,
            "A1_FP": a1_fp, "A1_FMR": a1_fp / len(imp_sorted),
            "A2_FP": a2_fp, "A2_FMR": a2_fp / n_imp2,
            "FN": fn, "FNMR": fn / n_gen, "TAR": 1 - fn / n_gen,
        })

    # A-1 stats
    imp1_pct = {f"p{q}": float(np.percentile(imp1, q)) for q in (50, 90, 95, 99, 99.9, 99.99)}
    gt_cur_a1 = int((imp1 >= CURRENT_THRESHOLD).sum())

    # concentration: among top 100 hard negatives, how many identities / max per identity
    top_ident_sorted = sorted(top_ident_pairs.items(), key=lambda kv: -kv[1])

    # per-person max impostor score in A-1
    reps_pid = [uniq_list[inv[r]] for r in reps]
    # compute per-representative max against others
    R = V[reps]
    per_rep_max = {}
    for i in range(0, len(reps), 512):
        S = R[i:i + 512] @ R.T
        for r in range(S.shape[0]):
            gi = i + r
            row = np.delete(S[r], gi)
            per_rep_max[reps_pid[gi]] = float(row.max())
    top_max_people = sorted(per_rep_max.items(), key=lambda kv: -kv[1])[:15]

    summary = {
        "dataset": {"people": 5749, "images": 13233, "valid_embeddings": int(n_valid),
                    "identities_with_valid": int(len(uniq)),
                    "identities_ge2_valid": int(n_gen_persons)},
        "cosine_equivalence_max_abs_diff": max_diff,
        "genuine": {
            "pairs": int(n_gen),
            "mean": float(gen_scores.mean()), "std": float(gen_scores.std()),
            "min": float(gen_scores.min()), "max": float(gen_scores.max()),
            "percentiles": {f"p{q}": float(np.percentile(gen_scores, q)) for q in (1, 5, 10, 25, 50, 75, 90, 95, 99)},
            "person_macro_mean": float(person_means.mean()),
            "person_macro_std": float(person_means.std()),
            "person_macro_fnmr_current": float(np.mean(person_fnmrs)),
            "pair_weighted_fnmr_current": float((gen_scores < CURRENT_THRESHOLD).mean()),
            "top_person_by_pairs": max(per_person, key=lambda x: x["pairs"]),
        },
        "impostor_A1_representative": {
            "pairs": int(n_imp1), "mean": float(imp1.mean()), "std": float(imp1.std()),
            "min": float(imp1.min()), "max": float(imp1.max()), "percentiles": imp1_pct,
            "count_ge_current": gt_cur_a1, "fmr_current": gt_cur_a1 / n_imp1,
            "identities": int(len(uniq)),
        },
        "impostor_A2_all_image_pairs": imp2,
        "threshold_metrics": rows_out,
        "curves": {
            "auc_A1": auc1, "auc_A2": auc2,
            "eer_A1": eer1, "eer_threshold_A1": t_eer1,
            "eer_A2": eer2, "eer_threshold_A2": t_eer2,
            "TAR_at_FMR_0.1pct_A1": tar01, "threshold_at_FMR_0.1pct_A1": t01,
            "TAR_at_FMR_0.01pct_A1": tar001, "threshold_at_FMR_0.01pct_A1": t001,
            "TAR_at_FMR_0.001pct_A1": tar0001, "threshold_at_FMR_0.001pct_A1": t0001,
            "TAR_at_FMR_0.1pct_A2": tar01_b, "threshold_at_FMR_0.1pct_A2": t01_b,
            "TAR_at_FMR_0.01pct_A2": tar001_b, "threshold_at_FMR_0.01pct_A2": t001_b,
            "TAR_at_FMR_0.001pct_A2": tar0001_b, "threshold_at_FMR_0.001pct_A2": t0001_b,
        },
        "threshold_sensitivity": sensitivity,
        "current_threshold": CURRENT_THRESHOLD,
        "current_threshold_metrics": cur_row,
        "hard_negatives": {
            "top_100_scores": [p[0] for p in top_pairs[:10]],
            "distinct_identities_in_top100": len(top_ident_pairs),
            "max_pairs_per_identity_in_top100": top_ident_sorted[0][1] if top_ident_sorted else 0,
            "top_identities_in_top100": [{"person_id": k, "count": v} for k, v in top_ident_sorted[:10]],
            "top_per_rep_max": [{"person_id": k, "max_impostor_sim": v} for k, v in top_max_people],
        },
        "timing": {"evaluate_seconds": time.time() - t_start},
        "artifacts": {
            "genuine_scores": "develop/faceid/benchmark/results/genuine_scores.npy",
            "impostor_scores": "develop/faceid/benchmark/results/impostor_scores.npz",
            "impostor_hist_A2": "develop/faceid/benchmark/cache/impostor_hist_A2.npy",
        },
    }
    (RESULTS_DIR / "summary_eval.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    print("\n===== EXPERIMENT A (current threshold 0.40) =====")
    print(f"genuine pairs {n_gen:,} | impostor A-1 {n_imp1:,} | impostor A-2 {n_imp2:,}")
    print(f"current t={CURRENT_THRESHOLD}: TP={cur_row['TP']} FN={cur_row['FN']} FP(A1)={cur_row['FP']} "
          f"FMR={cur_row['FMR']:.6%} FNMR={cur_row['FNMR']:.4%} TAR={cur_row['TAR']:.4%}")
    print(f"A-2 FP at current: {imp2['count_ge_current']}  FMR={imp2['fmr_current']:.6%}")
    print("\n===== EXPERIMENT B =====")
    print("  t     FP(A1)   FMR      FNMR     TAR")
    for r in rows_out:
        print(f"  {r['threshold']:.3f} {r['FP']:8d} {r['FMR']:9.6%} {r['FNMR']:8.4%} {r['TAR']:8.4%}")
    print(f"AUC A1={auc1:.6f}  AUC A2={auc2:.6f}")
    print(f"EER A1={eer1:.4%} @ t={t_eer1}   EER A2={eer2:.4%} @ t={t_eer2}")
    print(f"TAR@FMR0.01% A1: {tar001} @ t={t001}   A2: {tar001_b} @ t={t001_b}")
    print(f"TAR@FMR0.001% A1: {tar0001} @ t={t0001}   A2: {tar0001_b} @ t={t0001_b}")
    print("\n===== EXPERIMENT D =====")
    print(f"A-2 max impostor={imp2['max']:.4f} mean={imp2['mean']:.4f} std={imp2['std']:.4f}")
    print("A-2 percentiles:", {k: round(v, 4) for k, v in imp2["percentiles"].items()})
    print(f"top100 hard negative distinct identities: {len(top_ident_pairs)}; top identity count: {top_ident_sorted[:3]}")
    print(f"bottom100 genuine scores: {float(gen_scores[bottom_idx].min()):.4f} .. {float(gen_scores[bottom_idx].max()):.4f}")
    print(f"[done] {time.time() - t_start:.1f}s -> {RESULTS_DIR / 'summary_eval.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
