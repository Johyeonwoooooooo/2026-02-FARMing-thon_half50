"""Experiment C: threshold calibration on a person-disjoint split + independent test,
plus statistical confidence analysis for FMR.

Split (by identity, seed 42): 30% calibration identities, 70% test identities.
No identity appears in both splits.

Calibration impostor scores : representative image per identity (same as A-1)
Test impostor scores       : representative image per identity
Genuine scores             : all same-identity pairs within each split
"""

from __future__ import annotations

import csv
import json
import math
import sys
import time
from pathlib import Path

import numpy as np
from scipy.stats import beta as beta_dist

BENCH = Path(__file__).resolve().parent
sys.path.insert(0, str(BENCH))
sys.path.insert(0, str(BENCH.parent))

from paths import (  # noqa: E402
    CACHE_DIR, INDEX_CSV, RESULTS_DIR, CURRENT_THRESHOLD, TARGET_FMR, TARGET_FNMR,
    RANDOM_SEED, EMBEDDINGS_NPY, ensure_dirs,
)

STATUS_NPY = CACHE_DIR / "embeddings_status.npy"
FINE = np.round(np.arange(0.20, 0.8001, 0.001), 4)


def load():
    rows = list(csv.DictReader(open(INDEX_CSV, encoding="utf-8")))
    status = np.load(STATUS_NPY)
    E = np.load(EMBEDDINGS_NPY)
    valid = np.where(status == 1)[0]
    V = E[valid].astype(np.float32)
    V /= np.maximum(np.linalg.norm(V, axis=1, keepdims=True), 1e-12)
    persons_valid = np.array([rows[i]["person_id"] for i in valid])
    uniq, inv = np.unique(persons_valid, return_inverse=True)
    inv = inv.astype(np.int32)
    gen_scores = np.load(CACHE_DIR / "genuine_scores.npy")
    g_i = np.load(CACHE_DIR / "genuine_pair_i.npy")
    g_j = np.load(CACHE_DIR / "genuine_pair_j.npy")
    reps = np.load(CACHE_DIR / "representatives.npy")
    return rows, valid, V, uniq, inv, gen_scores, g_i, g_j, reps


def pairwise_scores(R: np.ndarray, block: int = 512) -> np.ndarray:
    P = len(R)
    chunks = []
    for i in range(0, P, block):
        S = R[i:i + block] @ R.T
        for r in range(S.shape[0]):
            gi = i + r
            if gi + 1 < P:
                chunks.append(S[r, gi + 1:].astype(np.float32))
    return np.concatenate(chunks)


def metrics(gen: np.ndarray, imp: np.ndarray, t: float) -> dict:
    tp = int((gen >= t).sum())
    fn = len(gen) - tp
    fp = int((imp >= t).sum())
    tn = len(imp) - fp
    return {
        "threshold": float(t), "genuine_pairs": int(len(gen)), "impostor_pairs": int(len(imp)),
        "TP": tp, "FN": fn, "FP": fp, "TN": tn,
        "FMR": fp / len(imp), "FNMR": fn / len(gen),
        "TAR": tp / len(gen), "TNR": tn / len(imp),
    }


def min_threshold_for_fmr(imp: np.ndarray, target: float) -> tuple[float, float]:
    """Smallest threshold t such that count(imp >= t)/N <= target.

    Returns (t_raw, t_rounded_up_4dp). Rounding up guarantees the constraint holds.
    """
    n = len(imp)
    k = int(math.floor(target * n))
    srt = np.sort(imp)  # ascending
    # FP(t) <= k  <=>  t > srt[n-k-1]  (the (k+1)-th largest)
    boundary = float(srt[n - k - 1])
    t_raw = float(np.nextafter(np.float32(boundary), np.float32(np.inf)))
    t_round = math.ceil(t_raw * 10000 - 1e-9) / 10000
    # safety: make sure constraint holds after rounding
    while int((imp >= t_round).sum()) > k:
        t_round += 0.0001
    return t_raw, round(t_round, 4)


def fmr_fn_curves(gen, imp, grid):
    gn = len(gen)
    srt = np.sort(imp)
    n = len(imp)
    fmr = np.array([(n - np.searchsorted(srt, t, side="left")) / n for t in grid])
    fnmr = np.array([(gen < t).mean() for t in grid])
    return fmr, fnmr


def finding_interval(gen, imp, fmr_target, fnmr_target, grid):
    fmr, fnmr = fmr_fn_curves(gen, imp, grid)
    ok = (fmr <= fmr_target) & (fnmr <= fnmr_target)
    if not ok.any():
        return None
    ts = grid[ok]
    return [float(ts.min()), float(ts.max())]


def cp_interval(k: int, n: int, alpha=0.05):
    """Clopper-Pearson two-sided 1-alpha CI and one-sided upper bound."""
    lo = 0.0 if k == 0 else float(beta_dist.ppf(alpha / 2, k, n - k + 1))
    hi = 1.0 if k == n else float(beta_dist.ppf(1 - alpha / 2, k + 1, n - k))
    one_sided_upper = 1.0 if k == n else float(beta_dist.ppf(1 - alpha, k + 1, n - k)) if k > 0 else float(1 - (alpha) ** (1.0 / n))
    return lo, hi, one_sided_upper


def cluster_bootstrap_fmr(R: np.ndarray, persons_pid: list[str], t: float, threshold_fp: bool, B=1000, seed=RANDOM_SEED):
    """Identity-level (cluster) bootstrap: resample identities with replacement.

    For each resample we recompute the FMR among the unordered pairs of the
    sampled identities using a precomputed FP indicator matrix.
    """
    P = len(R)
    # collect FP identity pairs (i < j) first (keeps the bootstrap O(#FP))
    pa, pb = [], []
    block = 512
    for i in range(0, P, block):
        S = R[i:i + block] @ R.T
        for r in range(S.shape[0]):
            gi = i + r
            if gi + 1 >= P:
                continue
            cols = np.nonzero(S[r, gi + 1:] >= t)[0] + (gi + 1)
            pa.append(np.full(cols.size, gi, dtype=np.int32))
            pb.append(cols.astype(np.int32))
    pa = np.concatenate(pa) if pa else np.zeros(0, np.int32)
    pb = np.concatenate(pb) if pb else np.zeros(0, np.int32)
    rng = np.random.default_rng(seed)
    rates = []
    denom = P * (P - 1)
    for _ in range(B):
        ids = rng.integers(0, P, size=P)
        w = np.bincount(ids, minlength=P).astype(np.float64)
        ordered_fp = 2.0 * float(np.dot(w[pa], w[pb]))
        rates.append(ordered_fp / denom)
    rates = np.array(rates)
    return {"B": B, "fp_identity_pairs": int(len(pa)), "mean": float(rates.mean()),
            "p2.5": float(np.percentile(rates, 2.5)),
            "p97.5": float(np.percentile(rates, 97.5)), "max": float(rates.max()),
            "fraction_zero": float((rates == 0).mean())}


def main() -> int:
    ensure_dirs()
    t_start = time.time()
    rows, valid, V, uniq, inv, gen_scores, g_i, g_j, reps = load()
    P = len(uniq)
    persons_gen = inv[g_i]
    reps_pids = [str(uniq[inv[r]]) for r in reps]

    rng = np.random.default_rng(RANDOM_SEED)
    perm = rng.permutation(P)
    n_cal = int(round(0.30 * P))
    cal_mask_p = np.zeros(P, dtype=bool)
    test_mask_p = np.zeros(P, dtype=bool)
    cal_mask_p[perm[:n_cal]] = True
    test_mask_p[perm[n_cal:]] = True
    cal_ids = perm[:n_cal]
    test_ids = perm[n_cal:]

    def describe(name, ids, mask):
        R = V[reps[ids]]
        imp = pairwise_scores(R)
        gm = mask[persons_gen]
        gen = gen_scores[gm]
        return {"name": name, "n_identities": int(len(ids)), "genuine_pairs": int(len(gen)),
                "impostor_pairs": int(len(imp)), "gen": gen, "imp": imp, "ids": ids,
                "gen_pids": [str(uniq[p]) for p in np.unique(persons_gen[gm])]}

    print("[1] building calibration/test splits ...")
    cal = describe("calibration", cal_ids, cal_mask_p)
    test = describe("test", test_ids, test_mask_p)
    for s in (cal, test):
        print(f"    {s['name']}: identities={s['n_identities']} genuine_pairs={s['genuine_pairs']:,} impostor_pairs={s['impostor_pairs']:,}")

    # ---------------- calibration: select thresholds ----------------
    print("[2] calibration: searching thresholds ...")
    gen_c, imp_c = cal["gen"], cal["imp"]
    fmr_c, fnmr_c = fmr_fn_curves(gen_c, imp_c, FINE)

    def curve_at(t):
        return int(round(float(fmr_c[np.argmin(np.abs(FINE - t))]), 6)), int(round(float(fnmr_c[np.argmin(np.abs(FINE - t))]), 6))

    # 1) smallest threshold with FMR<=0.01%  (minimizes FNMR within constraint)
    t_fmr_raw, t_fmr = min_threshold_for_fmr(imp_c, TARGET_FMR)
    # 2) same -> cal FNMR at t_fmr
    # 3) conservative FMR <= 0.001%
    t_cons_raw, t_cons = min_threshold_for_fmr(imp_c, TARGET_FMR / 10)
    # 4) EER on calibration fine grid
    diff = fmr_c - fnmr_c
    t_eer, eer_c = None, None
    for k in range(len(FINE) - 1):
        if diff[k] >= 0 and diff[k + 1] <= 0:
            denom = diff[k] - diff[k + 1]
            a = diff[k] / denom if denom > 0 else 0.5
            eer_c = float(fmr_c[k] + a * (fmr_c[k + 1] - fmr_c[k]))
            t_eer = round(float(FINE[k] + a * (FINE[k + 1] - FINE[k])), 4)
            break
    # 5) feasible interval FMR<=0.01% & FNMR<=1% on calibration
    interval = finding_interval(gen_c, imp_c, TARGET_FMR, TARGET_FNMR, FINE)

    candidates = {
        "t_fmr_0.01pct": t_fmr,
        "t_fmr_0.001pct": t_cons,
        "t_eer": t_eer,
        "t_feasible_low": interval[0] if interval else None,
        "t_feasible_high": interval[1] if interval else None,
        "t_current": CURRENT_THRESHOLD,
    }

    cal_metrics = {k: metrics(gen_c, imp_c, v) for k, v in candidates.items() if v is not None}

    # ---------------- test: fixed thresholds, no re-tuning ----------------
    print("[3] test: evaluating fixed thresholds ...")
    gen_t, imp_t = test["gen"], test["imp"]
    test_metrics = {k: metrics(gen_t, imp_t, v) for k, v in candidates.items() if v is not None}

    # test EER (only as a diagnostic)
    fmr_t, fnmr_t = fmr_fn_curves(gen_t, imp_t, FINE)
    diff_t = fmr_t - fnmr_t
    t_eer_t, eer_t = None, None
    for k in range(len(FINE) - 1):
        if diff_t[k] >= 0 and diff_t[k + 1] <= 0:
            denom = diff_t[k] - diff_t[k + 1]
            a = diff_t[k] / denom if denom > 0 else 0.5
            eer_t = float(fmr_t[k] + a * (fmr_t[k + 1] - fmr_t[k]))
            t_eer_t = round(float(FINE[k] + a * (FINE[k + 1] - FINE[k])), 4)
            break

    targets_met_test = {
        "t_fmr_0.01pct": {
            "FMR<=0.01%": test_metrics["t_fmr_0.01pct"]["FMR"] <= TARGET_FMR,
            "FNMR<=1%": test_metrics["t_fmr_0.01pct"]["FNMR"] <= TARGET_FNMR,
            "both": (test_metrics["t_fmr_0.01pct"]["FMR"] <= TARGET_FMR and
                     test_metrics["t_fmr_0.01pct"]["FNMR"] <= TARGET_FNMR),
        },
        "t_current": {
            "FMR<=0.01%": test_metrics["t_current"]["FMR"] <= TARGET_FMR,
            "FNMR<=1%": test_metrics["t_current"]["FNMR"] <= TARGET_FNMR,
            "both": (test_metrics["t_current"]["FMR"] <= TARGET_FMR and
                     test_metrics["t_current"]["FNMR"] <= TARGET_FNMR),
        },
    }

    # ---------------- statistical confidence on test impostor pairs ----------------
    print("[4] statistical confidence ...")
    def confidence_block(imp, gen, ids, t):
        n = len(imp)
        k = int((imp >= t).sum())
        lo, hi, upper = cp_interval(k, n)
        n_req = math.ceil(math.log(0.05) / math.log(1 - 1e-4))
        res = {
            "threshold": float(t),
            "impostor_pairs": int(n),
            "observed_fp": k,
            "observed_fmr": k / n,
            "cp95_two_sided_low": lo,
            "cp95_two_sided_high": hi,
            "one_sided_95_upper_independence": upper,
            "unique_identities": int(len(ids)),
            "pairs_for_rule_of_3_at_0.01pct": int(n_req),
            "rule_of_3_at_this_n": 3.0 / n,
            "cluster_level_rule_of_3_using_identities": 3.0 / len(ids),
        }
        return res

    conf = {
        "test_at_t_fmr_0.01pct": confidence_block(imp_t, gen_t, test["ids"], t_fmr),
        "test_at_current": confidence_block(imp_t, gen_t, test["ids"], CURRENT_THRESHOLD),
        "test_at_t_fmr_0.001pct": confidence_block(imp_t, gen_t, test["ids"], t_cons),
    }

    # identity-cluster bootstrap at t_fmr and at current (on test identities)
    R_test = V[reps[test["ids"]]]
    print("    cluster bootstrap (test, t_fmr) ...")
    boot_t = cluster_bootstrap_fmr(R_test, reps_pids, t_fmr, True, B=1000)
    print("    cluster bootstrap (test, current 0.40) ...")
    boot_cur = cluster_bootstrap_fmr(R_test, reps_pids, CURRENT_THRESHOLD, True, B=1000)
    conf["cluster_bootstrap_test_at_t_fmr"] = boot_t
    conf["cluster_bootstrap_test_at_current"] = boot_cur

    out = {
        "split": {"seed": RANDOM_SEED, "calibration_fraction": 0.30, "test_fraction": 0.70,
                  "calibration_identities": int(len(cal_ids)), "test_identities": int(len(test_ids)),
                  "calibration_genuine_pairs": cal["genuine_pairs"], "calibration_impostor_pairs": cal["impostor_pairs"],
                  "test_genuine_pairs": test["genuine_pairs"], "test_impostor_pairs": test["impostor_pairs"],
                  "disjoint": bool(len(set(cal_ids.tolist()) & set(test_ids.tolist())) == 0)},
        "calibration": {
            "t_fmr_0.01pct_raw": t_fmr_raw, "t_fmr_0.01pct": t_fmr,
            "t_fmr_0.001pct_raw": t_cons_raw, "t_fmr_0.001pct": t_cons,
            "t_eer": t_eer, "eer": eer_c,
            "feasible_interval_FMR0.01pct_and_FNMR1pct": interval,
            "feasible_interval_exists": interval is not None,
            "metrics": cal_metrics,
        },
        "test": {
            "metrics": test_metrics,
            "eer": eer_t, "t_eer": t_eer_t,
            "targets_met": targets_met_test,
        },
        "confidence": conf,
        "timing_seconds": time.time() - t_start,
    }
    (RESULTS_DIR / "summary_thresholds.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")

    # also write a small CSV for report tables
    with open(RESULTS_DIR / "calibration_test_metrics.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["split", "name", "threshold", "genuine_pairs", "impostor_pairs", "TP", "FN", "FP", "TN",
                    "FMR", "FNMR", "TAR"])
        for split_name, mm in (("calibration", cal_metrics), ("test", test_metrics)):
            for name, m in mm.items():
                w.writerow([split_name, name, m["threshold"], m["genuine_pairs"], m["impostor_pairs"],
                            m["TP"], m["FN"], m["FP"], m["TN"], f"{m['FMR']:.8f}", f"{m['FNMR']:.8f}", f"{m['TAR']:.8f}"])

    print("\n===== EXPERIMENT C =====")
    print(f"split: cal {len(cal_ids)} ids / test {len(test_ids)} ids (disjoint)")
    print(f"selected thresholds: t_fmr0.01%={t_fmr}  t_fmr0.001%={t_cons}  t_eer={t_eer}  interval={interval}")
    for name in candidates:
        if name not in test_metrics:
            continue
        m = test_metrics[name]
        print(f"  TEST {name:18s} t={m['threshold']:.4f}  FP={m['FP']:5d}/{m['impostor_pairs']}  FMR={m['FMR']:.6%}  "
              f"FN={m['FN']}/{m['genuine_pairs']}  FNMR={m['FNMR']:.4%}  TAR={m['TAR']:.4%}")
    print(f"targets met on test: {json.dumps(targets_met_test)}")
    print(f"confidence t_fmr: observed {conf['test_at_t_fmr_0.01pct']['observed_fp']} FP / {conf['test_at_t_fmr_0.01pct']['impostor_pairs']:,} pairs, "
          f"upper(1-sided 95%)={conf['test_at_t_fmr_0.01pct']['one_sided_95_upper_independence']:.3e}")
    print(f"cluster bootstrap t_fmr: {boot_t}")
    print(f"[done] {time.time() - t_start:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
