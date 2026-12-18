"""Generate the 5 benchmark figures (PNG 300 DPI + SVG) and the Korean report.

Inputs : develop/faceid/benchmark/results/summary_eval.json, summary_thresholds.json,
         summary_robustness.json, *.csv and develop/faceid/benchmark/cache/*.npy (scores/hist)
Outputs: develop/faceid/benchmark/figures/*.png|*.svg
         develop/faceid/benchmark/results/summary.json (consolidated)
         develop/faceid/benchmark/results/benchmark_report.md (Korean, 14 sections)

Zero-count safety: on log-scale error-rate plots, zeros are never drawn at an
arbitrary small value; they are omitted and reported as "0 observed".
"""

from __future__ import annotations

import csv
import importlib.metadata
import json
import os
import platform
import shutil
import sys
import time
from collections import Counter
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import cv2  # noqa: E402
import flask  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import scipy  # noqa: E402
import sklearn  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402

BENCH = Path(__file__).resolve().parent
sys.path.insert(0, str(BENCH))
sys.path.insert(0, str(BENCH.parent))

from paths import (  # noqa: E402
    CACHE_DIR, CURRENT_THRESHOLD, DATA_DIR, EMBEDDINGS_META, EMBEDDINGS_NPY,
    FIGURES_DIR, INDEX_CSV, LFW_ARCHIVE, RESULTS_DIR, RANDOM_SEED, TARGET_FMR,
    TARGET_FNMR, ensure_dirs,
)

# ------------------------------------------------------------------ style
BLUE = "#1f5fbf"
ORANGE = "#e07b1a"
TEAL = "#2a9d8f"
GREY = "#5b6778"
LIGHT_GREY = "#9aa5b4"
RED = "#c8372d"
GREEN = "#1e8e4e"
DARK = "#1c2430"

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 10,
    "axes.titlesize": 11.5,
    "axes.titleweight": "bold",
    "axes.labelsize": 10.5,
    "axes.edgecolor": "#333333",
    "axes.linewidth": 0.8,
    "axes.grid": True,
    "grid.color": "#d9dee7",
    "grid.linewidth": 0.6,
    "grid.alpha": 0.85,
    "figure.facecolor": "white",
    "axes.facecolor": "white",
    "savefig.facecolor": "white",
    "legend.frameon": False,
    "legend.fontsize": 8.8,
    "xtick.labelsize": 9,
    "ytick.labelsize": 9,
    "xtick.color": "#333333",
    "ytick.color": "#333333",
    "text.color": DARK,
    "axes.labelcolor": DARK,
    "svg.fonttype": "none",
})

RECOMMENDED = 0.43
CALIBRATED = 0.4201
CONSERVATIVE = 0.4892
FINE = np.round(np.arange(0.20, 0.8001, 0.001), 4)
HIST_LO, HIST_HI, NBINS = -1.0, 1.0, 20000


def save_fig(fig, name: str) -> None:
    out_png = FIGURES_DIR / f"{name}.png"
    out_svg = FIGURES_DIR / f"{name}.svg"
    fig.savefig(out_png, dpi=300, bbox_inches="tight", facecolor="white")
    fig.savefig(out_svg, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"[figure] {out_png.name} + .svg")


def pct(x: float, d: int = 4) -> str:
    return f"{x * 100:.{d}f}%"


def _positive_xy(x, y):
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    mask = y > 0
    return x[mask], y[mask], int((~mask).sum())


def load_json(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8"))


# ------------------------------------------------------------------ data
def load_inputs():
    ensure_dirs()
    ev = load_json(RESULTS_DIR / "summary_eval.json")
    th = load_json(RESULTS_DIR / "summary_thresholds.json")
    rob = load_json(RESULTS_DIR / "summary_robustness.json")
    meta = load_json(EMBEDDINGS_META) if EMBEDDINGS_META.exists() else {}
    gen = np.load(RESULTS_DIR / "genuine_scores.npy") if (RESULTS_DIR / "genuine_scores.npy").exists() \
        else np.load(CACHE_DIR / "genuine_scores.npy")
    if (CACHE_DIR / "scores_A1.npy").exists():
        imp1 = np.load(CACHE_DIR / "scores_A1.npy").astype(np.float32)
    else:
        imp1 = np.load(RESULTS_DIR / "impostor_scores.npz")["A1_scores_f16"].astype(np.float32)
    a2_hist = np.load(CACHE_DIR / "impostor_hist_A2.npy").astype(np.int64)
    if not (RESULTS_DIR / "genuine_scores.npy").exists():
        np.save(RESULTS_DIR / "genuine_scores.npy", gen)
    if not (RESULTS_DIR / "impostor_scores.npz").exists():
        edges = np.linspace(HIST_LO, HIST_HI, NBINS + 1)
        np.savez_compressed(RESULTS_DIR / "impostor_scores.npz",
                            A1_scores_f16=imp1.astype(np.float16),
                            A2_hist_counts=a2_hist, A2_hist_edges=edges)
    return ev, th, rob, meta, gen, imp1, a2_hist


def split_diagnostics(ev, th):
    """Explain calibration/test FNMR divergence by identity composition (seed 42)."""
    rows = list(csv.DictReader(open(INDEX_CSV, encoding="utf-8")))
    status = np.load(CACHE_DIR / "embeddings_status.npy")
    valid = np.where(status == 1)[0]
    E = np.load(EMBEDDINGS_NPY)[valid].astype(np.float32)
    E /= np.maximum(np.linalg.norm(E, axis=1, keepdims=True), 1e-12)
    pids = np.array([rows[i]["person_id"] for i in valid])
    uniq, inv = np.unique(pids, return_inverse=True)
    inv = inv.astype(np.int32)
    counts = np.bincount(inv)
    g_i = np.load(CACHE_DIR / "genuine_pair_i.npy")
    gen = np.load(CACHE_DIR / "genuine_scores.npy")
    persons_gen = inv[g_i]
    rng = np.random.default_rng(RANDOM_SEED)
    perm = rng.permutation(len(uniq))
    n_cal = int(round(0.30 * len(uniq)))
    cal_p = np.zeros(len(uniq), dtype=bool)
    cal_p[perm[:n_cal]] = True
    cal_m = cal_p[persons_gen]
    test_m = ~cal_m
    gt = 0.4201
    heavy = counts > 20
    heavy_gen = heavy[persons_gen]
    d = {
        "cal_fnmr_0.4201": float((gen[cal_m] < gt).mean()),
        "test_fnmr_0.4201": float((gen[test_m] < gt).mean()),
        "cal_mean": float(gen[cal_m].mean()),
        "test_mean": float(gen[test_m].mean()),
        "heavy_identity_count": int(heavy.sum()),
        "heavy_share_cal_pairs": float((cal_m & heavy_gen).sum() / cal_m.sum()),
        "heavy_share_test_pairs": float((test_m & heavy_gen).sum() / test_m.sum()),
        "small_cal_fnmr_0.4201": float((gen[cal_m & ~heavy_gen] < gt).mean()),
        "small_test_fnmr_0.4201": float((gen[test_m & ~heavy_gen] < gt).mean()),
        "small_cal_mean": float(gen[cal_m & ~heavy_gen].mean()),
        "small_test_mean": float(gen[test_m & ~heavy_gen].mean()),
        "cal_pairs": int(cal_m.sum()), "test_pairs": int(test_m.sum()),
        "cal_ids": int(th["split"]["calibration_identities"]),
        "test_ids": int(th["split"]["test_identities"]),
    }
    return d


def genuine_multi_image_stats():
    rows = list(csv.DictReader(open(RESULTS_DIR / "genuine_per_person.csv", encoding="utf-8")))
    withp = [r for r in rows if int(r["n_genuine_pairs"]) > 0]
    pairs = np.array([int(r["n_genuine_pairs"]) for r in rows], dtype=np.int64)
    tot = int(pairs.sum())
    order = np.argsort(-pairs)
    top_shares = {str(k): float(pairs[order[:k]].sum() / tot) for k in (10, 20, 50, 100)}
    buckets = []
    for lo, hi in ((2, 2), (3, 5), (6, 10), (11, 20), (21, 100000)):
        sel = [r for r in withp if lo <= int(r["n_valid_images"]) <= hi]
        if not sel:
            continue
        p = sum(int(r["n_genuine_pairs"]) for r in sel)
        fn = sum(int(r["n_genuine_pairs"]) * float(r["fnmr_at_current"]) for r in sel)
        mean = sum(int(r["n_genuine_pairs"]) * float(r["mean_sim"]) for r in sel) / max(p, 1)
        buckets.append({"range": f"{lo}-{hi if hi < 100000 else '+'}", "identities": len(sel),
                        "pairs": int(p), "fnmr_at_0.40": fn / max(p, 1), "mean_sim": mean})
    return {"total_pairs": tot, "identities_with_pairs": len(withp),
            "top_shares": top_shares, "buckets": buckets}


def hard_pair_details():
    rows = list(csv.DictReader(open(RESULTS_DIR / "hard_negative_pairs.csv", encoding="utf-8")))
    hn = [r for r in rows if r["type"] == "hard_negative"]
    hp = [r for r in rows if r["type"] == "hard_positive"]
    hp_count = Counter(r["person_a"] for r in hp)
    hn_count = Counter()
    for r in hn:
        hn_count[r["person_a"]] += 1
        hn_count[r["person_b"]] += 1
    return {
        "hard_negative_top10": hn[:10],
        "hard_positive_lowest10": hp[:10],
        "hard_positive_distinct_identities": len(hp_count),
        "hard_positive_top_identities": hp_count.most_common(10),
        "hard_positive_negative_scores": sum(1 for r in hp if float(r["score"]) < 0),
        "hard_negative_distinct_identity_mentions": len(hn_count),
    }


# ------------------------------------------------------------------ figures
def fig_similarity_distribution(ev, gen, imp1, a2_hist, n_imp2):
    edges = np.linspace(-0.4, 1.0, 281)  # width 0.005
    w = edges[1] - edges[0]
    centers = (edges[:-1] + edges[1:]) / 2
    g_counts, _ = np.histogram(gen, bins=edges)
    a1_counts, _ = np.histogram(imp1, bins=edges)
    # rebin A-2 histogram (width 1e-4 from -1..1) onto these edges
    idx = np.round((edges + 1.0) / 2.0 * NBINS).astype(int)
    a2_counts = np.array([a2_hist[idx[k]:idx[k + 1]].sum() for k in range(len(edges) - 1)], dtype=float)

    def density(counts, total):
        d = counts.astype(float) / (total * w)
        return np.where(d > 0, d, np.nan)

    gd = density(g_counts, len(gen))
    a1d = density(a1_counts, len(imp1))
    a2d = density(a2_counts, n_imp2)

    fig, axes = plt.subplots(1, 2, figsize=(12.6, 5.2))
    ax = axes[0]
    ax.plot(centers, a2d, color=TEAL, lw=1.2, ls="--", label="Impostor A-2 (all image pairs)")
    ax.plot(centers, a1d, color=ORANGE, lw=1.6, label="Impostor A-1 (1 representative / identity)")
    ax.plot(centers, gd, color=BLUE, lw=1.8, label="Genuine (same identity)")
    ax.axvline(CURRENT_THRESHOLD, color=GREY, ls=":", lw=1.2)
    ax.set_yscale("log")
    ax.set_xlim(-0.4, 1.0)
    top = np.nanmax(np.concatenate([a2d, a1d, gd]))
    ax.set_ylim(1e-6, top * 12.0)
    ax.annotate("Current\n0.40", xy=(CURRENT_THRESHOLD, top * 6.0), xytext=(0.425, top * 6.0),
                fontsize=7.6, color=GREY, va="center", ha="left")
    ax.set_xlabel("Cosine similarity")
    ax.set_ylabel("Probability density (log scale)")
    ax.set_title("(a) Genuine vs impostor similarity distributions")

    ax = axes[1]
    ax.plot(centers, a2d, color=TEAL, lw=1.2, ls="--")
    ax.plot(centers, a1d, color=ORANGE, lw=1.6)
    ax.plot(centers, gd, color=BLUE, lw=1.8)
    for t, ls, col, lab in (
        (CURRENT_THRESHOLD, "-", GREY, "Current 0.40"),
        (CALIBRATED, "--", "#4d7c0f", "Calibrated 0.4201"),
        (RECOMMENDED, ":", DARK, "Recommended 0.43"),
        (CONSERVATIVE, "-.", LIGHT_GREY, "Conservative 0.4892"),
    ):
        ax.axvline(t, color=col, ls=ls, lw=1.2, label=lab)
    ax.set_yscale("log")
    ax.set_xlim(0.25, 0.60)
    ax.set_xlabel("Cosine similarity")
    ax.set_ylabel("Probability density (log scale)")
    ax.set_title("(b) Overlap region (zoom)")
    ax.legend(loc="upper right", fontsize=7.8, framealpha=0.92, frameon=True,
              facecolor="white", edgecolor="#d9dee7")
    top_handles = [
        Line2D([0], [0], color=BLUE, lw=1.8, label="Genuine (same identity)"),
        Line2D([0], [0], color=ORANGE, lw=1.6, label="Impostor A-1 (1 representative / identity)"),
        Line2D([0], [0], color=TEAL, lw=1.2, ls="--", label="Impostor A-2 (all image pairs)"),
    ]
    fig.legend(handles=top_handles, loc="upper center", bbox_to_anchor=(0.5, 0.995),
               ncol=3, frameon=False, fontsize=8.8)
    fig.tight_layout(rect=(0, 0, 1, 0.92))
    save_fig(fig, "similarity_distribution")


def _roc_curves(gen, imp1, a2_hist, n_imp2):
    gen_sorted = np.sort(gen)
    imp1_sorted = np.sort(imp1)
    tpr = (len(gen_sorted) - np.searchsorted(gen_sorted, FINE, side="left")) / len(gen_sorted)
    fpr1 = (len(imp1_sorted) - np.searchsorted(imp1_sorted, FINE, side="left")) / len(imp1_sorted)
    suffix = np.cumsum(a2_hist[::-1])[::-1]
    a2_counts = np.array([suffix[min(int(np.searchsorted(np.linspace(HIST_LO, HIST_HI, NBINS + 1), t, side="left")),
                                     NBINS - 1)] for t in FINE], dtype=float)
    fpr2 = a2_counts / n_imp2
    return tpr, fpr1, fpr2


def fig_roc_curve(ev, gen, imp1, a2_hist, n_imp2):
    tpr, fpr1, fpr2 = _roc_curves(gen, imp1, a2_hist, n_imp2)
    o1 = np.argsort(fpr1)
    o2 = np.argsort(fpr2)
    fig, axes = plt.subplots(1, 2, figsize=(12.0, 5.0))
    ax = axes[0]
    ax.plot(np.r_[0, fpr1[o1], 1], np.r_[0, tpr[o1], 1], color=BLUE, lw=1.8,
            label=f"A-1 (AUC={ev['curves']['auc_A1']:.4f})")
    ax.plot(np.r_[0, fpr2[o2], 1], np.r_[0, tpr[o2], 1], color=ORANGE, lw=1.8,
            label=f"A-2 (AUC={ev['curves']['auc_A2']:.4f})")
    ax.plot([0, 1], [0, 1], color=LIGHT_GREY, lw=0.9, ls="--", label="Chance")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1.01)
    ax.set_xlabel("False match rate (FPR)")
    ax.set_ylabel("True match rate (TPR)")
    ax.set_title("(a) Full ROC curve (fine threshold sweep)")
    ax.legend(loc="lower right", fontsize=8.5)

    ax = axes[1]
    m1 = fpr1 <= 4.5e-4
    m2 = fpr2 <= 4.5e-4
    x1 = np.r_[0, fpr1[o1][fpr1[o1] <= 4.5e-4]]
    y1 = np.r_[0, tpr[o1][np.argsort(fpr1)][fpr1[o1] <= 4.5e-4]]
    # simpler explicit sorting for zoom
    p1 = sorted([(float(fpr1[k]), float(tpr[k])) for k in range(len(FINE)) if m1[k]])
    p2 = sorted([(float(fpr2[k]), float(tpr[k])) for k in range(len(FINE)) if m2[k]])
    ax.plot([0] + [p[0] for p in p1], [0] + [p[1] for p in p1], color=BLUE, lw=1.8, label="A-1")
    ax.plot([0] + [p[0] for p in p2], [0] + [p[1] for p in p2], color=ORANGE, lw=1.8, label="A-2")
    ax.axvline(TARGET_FMR, color=GREY, ls="--", lw=1.2, label="NIST target FMR = 0.01%")
    # operating points at current 0.40 and recommended 0.43 (full-dataset exact)
    sens = {round(float(r["threshold"]), 4): r for r in ev["threshold_sensitivity"]}
    for t, shape in ((0.4, "o"), (RECOMMENDED, "s")):
        r = sens.get(round(t, 4))
        if r is None:
            continue
        for fpr_key, col in (("A1_FMR", BLUE), ("A2_FMR", ORANGE)):
            ax.scatter([r[fpr_key]], [r["TAR"]], marker=shape, s=42, color=col, zorder=5,
                       edgecolor="white", linewidth=0.6)
    ax.set_xlim(0, 4.2e-4)
    # focus the low-FPR zoom on the informative TPR band (e.g. 0.975-1.000)
    near = [p[1] for p in p1 + p2 if p[0] >= 1e-5]
    lo = min(near) if near else 0.99
    ax.set_ylim(max(0.90, lo - 0.006), 1.0006)
    ax.set_xlabel("False match rate (FPR)")
    ax.set_ylabel("True match rate (TPR)")
    ax.set_title("(b) Low-FPR region (linear scale)")
    handles = [
        Line2D([0], [0], color=BLUE, lw=1.8, label="ROC A-1"),
        Line2D([0], [0], color=ORANGE, lw=1.8, label="ROC A-2"),
        Line2D([0], [0], color=GREY, ls="--", lw=1.2, label="FMR target 0.01%"),
        Line2D([0], [0], marker="o", color="none", markerfacecolor=GREY, markeredgecolor="white",
               markersize=8, label="Current t=0.40"),
        Line2D([0], [0], marker="s", color="none", markerfacecolor=GREY, markeredgecolor="white",
               markersize=8, label="Recommended t=0.43"),
    ]
    ax.legend(handles=handles, loc="lower right", fontsize=8.0, framealpha=0.92,
              frameon=True, facecolor="white", edgecolor="#d9dee7")
    fig.tight_layout()
    save_fig(fig, "roc_curve")


def _rate_curves(gen, imp1, a2_hist, n_imp2):
    gen_sorted = np.sort(gen)
    imp_sorted = np.sort(imp1)
    fnmr = np.searchsorted(gen_sorted, FINE, side="left") / len(gen_sorted)
    fmr1 = (len(imp_sorted) - np.searchsorted(imp_sorted, FINE, side="left")) / len(imp_sorted)
    edges = np.linspace(HIST_LO, HIST_HI, NBINS + 1)
    suffix = np.cumsum(a2_hist[::-1])[::-1]
    fmr2 = np.array([suffix[min(int(np.searchsorted(edges, t, side="left")), NBINS - 1)] / n_imp2
                     for t in FINE], dtype=float)
    return fmr1, fmr2, fnmr


def fig_threshold_analysis(ev, gen, imp1, a2_hist, n_imp2):
    fmr1, fmr2, fnmr = _rate_curves(gen, imp1, a2_hist, n_imp2)
    fig, axes = plt.subplots(1, 2, figsize=(12.0, 4.8))
    zero_notes = []
    for ax, curves, labels, colors, target, target_label, title, ylabel in (
        (axes[0], [fmr1, fmr2], ["FMR A-1", "FMR A-2"], [BLUE, ORANGE], TARGET_FMR,
         "NIST FMR target 0.01%", "(a) False match rate vs threshold", "False match rate (log scale)"),
        (axes[1], [fnmr], ["FNMR (genuine)"], [BLUE], TARGET_FNMR,
         "NIST FNMR target 1%", "(b) False non-match rate vs threshold", "False non-match rate (log scale)"),
    ):
        for arr, lab, col in zip(curves, labels, colors):
            x, y, n_zero = _positive_xy(FINE, arr)
            ax.plot(x, y, color=col, lw=1.8, label=lab)
            if n_zero:
                zero_notes.append(f"{lab}: {n_zero} zero-count threshold(s) omitted")
        ax.axhline(target, color=GREY, ls="--", lw=1.2, label=target_label)
        ax.set_yscale("log")
        ax.set_xlim(0.20, 0.80)
        ax.set_xlabel("Similarity threshold")
        ax.set_ylabel(ylabel)
        ax.set_title(title)
    thresholds = [
        (CURRENT_THRESHOLD, "-", GREY, "Current 0.40"),
        (CALIBRATED, "--", "#4d7c0f", "Calibrated 0.4201"),
        (RECOMMENDED, ":", DARK, "Recommended 0.43"),
        (CONSERVATIVE, "-.", LIGHT_GREY, "Conservative 0.4892"),
    ]
    for ax in axes:
        for t, ls, col, _ in thresholds:
            ax.axvline(t, color=col, ls=ls, lw=1.0, alpha=0.85)
    # panel (a): two separate legends in free areas (curve legend upper right,
    # threshold-line legend lower left) so neither covers the data.
    curve_handles = [
        Line2D([0], [0], color=BLUE, lw=1.8, label="FMR A-1"),
        Line2D([0], [0], color=ORANGE, lw=1.8, label="FMR A-2"),
        Line2D([0], [0], color=GREY, ls="--", lw=1.2, label="NIST FMR target 0.01%"),
    ]
    leg_curves = axes[0].legend(handles=curve_handles, loc="upper right", fontsize=8.0,
                                framealpha=0.92, frameon=True, facecolor="white",
                                edgecolor="#d9dee7")
    axes[0].add_artist(leg_curves)
    fnmr_handles = [
        Line2D([0], [0], color=BLUE, lw=1.8, label="FNMR (genuine)"),
        Line2D([0], [0], color=GREY, ls="--", lw=1.2, label="NIST FNMR target 1%"),
    ]
    axes[1].legend(handles=fnmr_handles, loc="upper left", fontsize=8.0, framealpha=0.92,
                   frameon=True, facecolor="white", edgecolor="#d9dee7")
    handles = [Line2D([0], [0], color=col, ls=ls, lw=1.2, label=lab)
               for _, ls, col, lab in thresholds]
    axes[0].legend(handles=handles, loc="lower left", fontsize=7.4, title="Thresholds",
                   title_fontsize=7.6, framealpha=0.92, frameon=True,
                   facecolor="white", edgecolor="#d9dee7")
    fig.tight_layout()
    save_fig(fig, "threshold_analysis")
    if zero_notes:
        print("[zero-safe]", "; ".join(zero_notes))


def fig_threshold_comparison(ev):
    sens = {round(float(r["threshold"]), 4): r for r in ev["threshold_sensitivity"]}
    ths = [0.4, CALIBRATED, RECOMMENDED, CONSERVATIVE]
    labels = ["Current\n0.40", "Calibrated\n0.4201", "Recommended\n0.43", "Conservative\n0.4892"]
    a1 = [sens[round(t, 4)]["A1_FMR"] for t in ths]
    a2 = [sens[round(t, 4)]["A2_FMR"] for t in ths]
    fn = [sens[round(t, 4)]["FNMR"] for t in ths]
    x = np.arange(len(ths))
    w = 0.36
    fig, axes = plt.subplots(1, 2, figsize=(12.0, 4.7))
    ax = axes[0]
    b1 = ax.bar(x - w / 2, a1, w, color=BLUE, label="A-1 (representative pairs)")
    b2 = ax.bar(x + w / 2, a2, w, color=ORANGE, label="A-2 (all image pairs)")
    ax.axhline(TARGET_FMR, color=GREY, ls="--", lw=1.2, label="NIST target 0.01%")
    # zero-safe: only draw log bars for positive observed values; annotate zeros explicitly
    for vals, bars, off in ((a1, b1, -w / 2), (a2, b2, w / 2)):
        for xi, v, bar in zip(x, vals, bars):
            if v > 0:
                ax.text(xi + off, v * 1.18, f"{v * 100:.4g}%", ha="center", va="bottom",
                        fontsize=7.2, rotation=90, color=DARK)
            else:
                bar.set_height(np.nan)
                ax.text(xi + off, 1.2e-7, "0 observed", ha="center", va="bottom",
                        fontsize=6.5, rotation=90, color=GREY)
    ax.set_yscale("log")
    ax.set_ylim(5e-7, 5e-2)
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylabel("False match rate (log scale)")
    ax.set_title("(a) Full-dataset FMR by threshold")
    ax.legend(loc="upper right", fontsize=7.8)

    ax = axes[1]
    bars = ax.bar(x, fn, 0.52, color=BLUE)
    for xi, v in zip(x, fn):
        ax.text(xi, v + 0.0006, f"{v * 100:.4f}%", ha="center", va="bottom", fontsize=8.2, color=DARK)
    ax.axhline(TARGET_FNMR, color=GREY, ls="--", lw=1.2, label="NIST target 1%")
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylim(0, max(fn + [TARGET_FNMR]) * 1.25)
    ax.set_ylabel("False non-match rate (linear)")
    ax.set_title("(b) Full-dataset FNMR by threshold (genuine pairs)")
    ax.legend(loc="upper left", fontsize=8.0)
    fig.tight_layout()
    save_fig(fig, "threshold_comparison")


def fig_robustness(rob_s):
    rows = list(csv.DictReader(open(RESULTS_DIR / "robustness_results.csv", encoding="utf-8")))
    idx = {(r["condition"], r["template_mode"], r["threshold_name"]): r for r in rows}
    conds = rob_s["conditions"]
    short = {
        "original": "Original",
        "webcam_like_320x240_jpeg70": "Webcam-like\n320x240 JPEG70",
        "lowres_64": "Low-res\n64x64",
        "jpeg_q40": "JPEG\nQ40",
        "dark_0.6": "Dark\nx0.6",
        "bright_1.3": "Bright\nx1.3",
        "blur_weak": "Weak blur",
        "flip": "Horizontal\nflip",
    }
    x = np.arange(len(conds))
    w = 0.36
    gm_s = [float(idx[(c, "single", "current_0.40")]["genuine_mean"]) for c in conds]
    gm_m = [float(idx[(c, "multi_up_to_3", "current_0.40")]["genuine_mean"]) for c in conds]
    fn_s = [float(idx[(c, "single", "current_0.40")]["FNMR"]) * 100 for c in conds]
    fn_m = [float(idx[(c, "multi_up_to_3", "current_0.40")]["FNMR"]) * 100 for c in conds]
    fig, axes = plt.subplots(1, 2, figsize=(13.0, 5.2))
    ax = axes[0]
    ax.bar(x - w / 2, gm_s, w, color=BLUE, label="Single template (1 image)")
    ax.bar(x + w / 2, gm_m, w, color=ORANGE, label="Multi template (up to 3 images)")
    for xi, a, b in zip(x, gm_s, gm_m):
        ax.text(xi - w / 2, a + 0.012, f"{a:.3f}", ha="center", va="bottom", fontsize=6.8, rotation=90)
        ax.text(xi + w / 2, b + 0.012, f"{b:.3f}", ha="center", va="bottom", fontsize=6.8, rotation=90)
    ax.set_xticks(x)
    ax.set_xticklabels([short.get(c, c) for c in conds], rotation=28, ha="right", fontsize=8.2)
    ax.set_ylim(0, 0.92)
    ax.set_ylabel("Mean genuine cosine similarity")
    ax.set_title("(a) Genuine similarity by condition")
    ax.legend(loc="upper right", fontsize=7.8)

    ax = axes[1]
    ax.bar(x - w / 2, fn_s, w, color=BLUE, label="Single template")
    ax.bar(x + w / 2, fn_m, w, color=ORANGE, label="Multi template")
    for xi, a, b in zip(x, fn_s, fn_m):
        ax.text(xi - w / 2, a + 0.05, f"{a:.2f}", ha="center", va="bottom", fontsize=6.8, rotation=90)
        ax.text(xi + w / 2, b + 0.05, f"{b:.2f}", ha="center", va="bottom", fontsize=6.8, rotation=90)
    ax.set_xticks(x)
    ax.set_xticklabels([short.get(c, c) for c in conds], rotation=28, ha="right", fontsize=8.2)
    ax.set_ylim(0, max(fn_s) * 1.35 + 0.2)
    ax.set_ylabel("FNMR at threshold 0.40 (%)")
    ax.set_title("(b) Genuine false rejection by condition")
    ax.legend(loc="upper right", fontsize=7.8)
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    fig.text(0.5, -0.02,
             "Probe = 4th valid image per identity (n=300; enrollment images disjoint, first 1 vs up to 3). "
             "All probes detected (300/300); artificial image transforms only, not real-world validation.",
             ha="center", va="top", fontsize=8.0, color=GREY)
    save_fig(fig, "robustness")


# ------------------------------------------------------------------ report
def build_report(ev, th, rob, meta, gen, imp1, a2_hist, split_d, multi, hard, sens_map, env, sizes):
    D = ev["dataset"]
    cur = ev["current_threshold_metrics"]
    a2s = ev["impostor_A2_all_image_pairs"]
    a1s = ev["impostor_A1_representative"]
    curves = ev["curves"]
    g = ev["genuine"]
    cal = th["calibration"]
    test = th["test"]
    cmetrics = cal["metrics"]
    tmetrics = test["metrics"]
    conf = th["confidence"]
    sw = sens_map
    s40 = sw[0.4]
    s43 = sw[RECOMMENDED]
    s4201 = sw[CALIBRATED]
    scons = sw[CONSERVATIVE]
    n_valid = sizes["n_valid"]
    tm = meta.get("timing", {})

    test_targets = test["targets_met"]
    current_test = tmetrics["t_current"]
    rec_test = tmetrics["t_fmr_0.01pct"]
    cons_test = tmetrics["t_fmr_0.001pct"]
    cal_sim_feasible = cal["feasible_interval_exists"]

    L = []
    A = L.append
    A("# 얼굴인식 1:1 본인확인 성능 평가 보고서 — LFW 공개 데이터셋\n")
    A(f"- 작성일: {time.strftime('%Y-%m-%d')}")
    A("- 대상: 복지 서비스 얼굴인식 프로토타입(`faceid/`, 서비스 코드·임계값·DB 변경 없음)")
    A("- **주의: 본 보고서는 NIST 인증 결과가 아니며, LFW 공개 데이터셋에서의 오프라인 측정 결과다.** "
      "NIST SP 800-63A-4의 1:1 비교 기준 수치(FMR ≤ 0.01%, FNMR ≤ 1%)는 목표 기준으로만 인용했다.\n")

    # 1
    A("## 1. 목적\n")
    A("복지 서비스의 얼굴인식 1:1 본인확인 기능(등록된 본인 임베딩과 입력 얼굴의 동일인 여부 판정)을 "
      "기존 서비스 파이프라인·임계값을 변경하지 않고 LFW(Labeled Faces in the Wild) 공개 데이터셋에서 정량 평가한다. "
      "실험 A~F로 현재 임계값의 실측 성능, 임계값 탐색, 인물 단위 Calibration/Test 검증, 어려운 타인 사례, "
      "영상 조건 강건성, 실제 웹캠 검증 도구를 다룬다. 평가 목표는 NIST SP 800-63A-4 1:1 비교 기준의 "
      "FMR ≤ 0.01%(0.0001) 및 FNMR ≤ 1%(0.01)이며, 미달 시 실측값과 목표값을 구분해 보고한다.\n")

    # 2
    A("## 2. 데이터셋 출처\n")
    A("- 데이터셋: **LFW (Labeled Faces in the Wild)** — 공개 얼굴 인식 벤치마크.")
    A("- 다운로드: `https://ndownloader.figshare.com/files/5976018` (scikit-learn LFW 미러 아카이브)")
    A("- SHA256: `055f7d9c632d7370e6fb4afc7468d40f970c34a80d4c6f50ffec63f5a8d536c0` — 다운로드 파일 검증 완료")
    A(f"- 파일: `develop/faceid/benchmark/data/lfw.tgz` ({sizes['archive_mb']:.1f} MB), 압축 해제 후 13,233개 JPEG")
    A("- 개인정보 처리: 폴더명을 알파벳순으로 익명 ID `P0001`~`P5749`로 치환. "
      "결과·보고서에는 익명 ID만 사용하며, 원본 이름 매핑 `develop/faceid/benchmark/data/person_map.csv`는 결과에 포함하지 않는다.")
    A("- 데이터/임베딩 캐시는 `.gitignore`로 Git 제외(`develop/faceid/benchmark/data/`, `develop/faceid/benchmark/cache/`, `develop/faceid/benchmark/webcam_data/`).\n")

    # 3
    A("## 3. 인원·이미지 수\n")
    A(f"| 항목 | 값 |")
    A(f"|---|---:|")
    A(f"| 인물 수 | {D['people']:,}명 |")
    A(f"| 이미지 수 | {D['images']:,}장 |")
    A(f"| 2장 이상 보유 인물 | {D['identities_ge2_valid']:,}명 |")
    A(f"| 1장만 보유 인물 | {D['people'] - D['identities_ge2_valid']:,}명 |")
    A(f"| 유효 임베딩 | {n_valid:,} / {D['images']:,} ({n_valid / D['images'] * 100:.2f}%) |")
    A(f"| 검출 실패(무단 제외 없음) | {sizes['no_face']:,}장 ({sizes['no_face'] / D['images'] * 100:.4f}%) |")
    A(f"| 처리 오류 | {sizes['errors']}장 |")
    A(f"| 다중 얼굴 검출 이미지 | {sizes['multi_face']:,}장 ({sizes['multi_face'] / D['images'] * 100:.2f}%) — 기존 로직대로 가장 큰 얼굴 1개 사용 |")
    A(f"| 동일인(genuine) 쌍 | {g['pairs']:,}쌍 (2장 이상 보유 {D['identities_ge2_valid']}명의 모든 서로 다른 이미지 조합, i<j 1회) |")
    A(f"| 타인 A-1 (인물별 대표 1장) | {a1s['pairs']:,}쌍 ({a1s['identities']:,}명, seed 42 고정) |")
    A(f"| 타인 A-2 (전체 이미지 간) | {a2s['count']:,}쌍 (모든 서로 다른 인물의 이미지 조합, 전수 계산) |\n")
    A("검출 실패율은 별도로 보고했으며 실패 이미지를 임의로 제외하지 않았다. LFW 250×250 얼굴 중심 크롭 특성상 "
      "13,233장 모두 YuNet 검출에 성공했다. 이는 실제 웹캠 환경의 검출률로 일반화할 수 없다.\n")

    # 4
    A("## 4. 환경\n")
    A(f"- OS: {env['os']}, Python {env['python']}, CPU only ({env['cpus']} logical CPUs), GPU 미사용")
    A(f"- 라이브러리: opencv-python {env['cv2']}, NumPy {env['numpy']}, SciPy {env['scipy']}, "
      f"scikit-learn {env['sklearn']}, matplotlib {env['matplotlib']}, Flask {env['flask']}")
    A("- 모델(기존 서비스와 동일, 교체 없음): YuNet 2023mar 얼굴 검출 + SFace 2021dec 128차원 임베딩, "
      "정렬(`alignCrop`) 및 코사인 유사도(`FaceRecognizerSF_FR_COSINE`) 그대로 사용")
    A(f"- 임베딩 추출: 이미지당 1회 추론·캐싱, 평균 {sizes['avg_ms']:.1f} ms/장, "
      f"전체 {sizes['total_infer_s']:.1f}초 ({sizes['ips']:.1f} img/s), 초기 100장 스모크 테스트 후 전체 실행")
    A("- 하드웨어/임베딩 추출 시점에 따라 시간은 달라질 수 있다.\n")

    # 5
    A("## 5. 방법\n")
    A("- **재사용 원칙**: 기존 `faceid.FaceEngine`(YuNet + SFace, 검출 score≥0.80, NMS 0.30, top_k 5000, input 320×320, "
      "가장 큰 얼굴 1개), `Gallery`(참여자별 다중 임베딩 최대 유사도), `VideoMatcher`(window 15, min_samples 8, ratio 0.70, "
      "3프레임 연속 미검출 시 버퍼 초기화)를 변경 없이 재사용했다. 실험 당시 서비스 임계값 `SIM_THRESHOLD = 0.40`을 그대로 사용했다.")
    A(f"- **임베딩·유사도**: 각 이미지 128-d 임베딩을 L2 정규화해 저장하고 유사도를 NumPy 행렬곱(dot)으로 계산했다. "
      f"OpenCV 코사인 유사도와 무작위 150쌍 비교 시 최대 절대 차이 {ev['cosine_equivalence_max_abs_diff']:.2e}로 동일함을 확인했다.")
    A("- **쌍 구성(중복 금지)**: 모든 쌍은 i<j 순서 없는 쌍으로 한 번만 집계했다(A-B/B-A 중복 없음). "
      "동일인 쌍은 자기 자신·단순 변형을 제외한 서로 다른 이미지 조합이다. "
      "A-1은 인물별 대표 1장만 사용한 부분집합, A-2는 모든 인물 간 모든 이미지 조합의 전수 계산이다. "
      "두 결과를 합산하거나 중복 집계하지 않고 각각 별도 지표로 보고한다.")
    A("- **실험 A**: 현재 임계값 0.40에서 동일인 전체 쌍 + 인물별 평균, 타인 A-1 전체 조합(16,522,626쌍), "
      "타인 A-2 전수(87,307,271쌍, 블록 행렬곱 + 1e-4 폭 히스토그램 및 주요 임계값 정확 카운트).")
    A("- **실험 B**: 임계값 0.20~0.80(지정 14개 + 0.001 단위 세밀 탐색)에서 TP/TN/FP/FN, FMR, FNMR, TAR, TNR, "
      "Balanced Accuracy, ROC-AUC, EER, TAR@FMR 0.1%/0.01%/0.001%를 산출했다. Accuracy 단독 평가는 사용하지 않았다.")
    A("- **실험 C**: 인물 ID 기준 30% Calibration(1,725명) / 70% Test(4,024명), seed 42, 인물 누수 없음. "
      "Calibration에서 (1) FMR≤0.01% 최소 임계값, (2) 그중 FNMR 최소, (3) FMR≤0.001% 보수적 임계값, "
      "(4) EER 임계값, (5) FMR≤0.01% & FNMR≤1% 동시 만족 구간을 선정하고 Test에 고정 적용했다. "
      "Test 결과를 보고 임계값을 재조정하지 않았다.")
    A("- **실험 D**: A-2 타인 유사도 상위 100쌍, 통계량/percentile/임계값 초과 쌍 수, 특정 인물 집중도, "
      "동일인 하위 100쌍을 익명 ID로 분석했다. 라벨 오류 가능성은 언급하되 가족/쌍둥이로 단정하지 않는다.")
    A("- **실험 E**: LFW에서 유효 이미지 4장 이상인 610명 중 seed 42로 300명 선택. 앞 3장을 등록(단일=첫 1장, "
      "다중=최대 3장, 최대 유사도 집계), 4번째 이미지를 별도 검증 이미지로 사용. 원본/저해상도/JPEG/밝기/블러/좌우반전 "
      "변형은 인위적 강건성 실험 전용이며 실제 환경 검증이 아니다.")
    A("- **실험 F**: 기존 서비스 앱과 분리된 로컬 웹캠 검증 도구(`develop/faceid/benchmark/webcam_test.py`). "
      "실제 참여자 촬영·실시간 세션·다중 프레임 규칙·타인 비교·CSV 기록·전체 삭제·동의 절차를 구현했다.\n")

    # 6
    A("## 6. 현재 임계값(0.40) 실측\n")
    A(f"- 동일인: TP {cur['TP']:,}, FN {cur['FN']:,}, **FNMR {pct(cur['FNMR'])}**, TAR {pct(cur['TAR'])} (쌍 {cur['genuine_pairs']:,})")
    A(f"- 타인 A-1: FP {cur['FP']:,} / {cur['impostor_pairs']:,}, **FMR {pct(cur['FMR'], 6)}**, TNR {pct(cur['TNR'], 6)}")
    A(f"- 타인 A-2(전체 이미지 쌍): FP {a2s['count_ge_current']:,} / {a2s['count']:,}, **FMR {pct(a2s['fmr_current'], 6)}**")
    A(f"- 타인 Test(실험 C 고정 분할): FP {current_test['FP']:,} / {current_test['impostor_pairs']:,}, "
      f"**FMR {pct(current_test['FMR'], 6)}**, FNMR {pct(current_test['FNMR'])}")
    A("")
    A(f"- 해석: 현재 0.40은 **FNMR 목표(≤1%)는 충족**(동일인 {pct(cur['FNMR'])}), 그러나 "
      f"**FMR 목표(≤0.01%)는 A-1({pct(cur['FMR'], 6)}), A-2({pct(a2s['fmr_current'], 6)}), "
      f"Test({pct(current_test['FMR'], 6)}) 모두에서 초과**한다. Balanced Accuracy "
      f"{pct(cur['balanced_accuracy'])}는 참고용이며, Accuracy 단독으로 평가하지 않았다.\n")
    A("![Similarity distributions](../figures/similarity_distribution.png)\n")

    # 7
    A("## 7. 최적 임계값 탐색 (실험 B)\n")
    A("### 7.1 지정 임계값 표 (타인 지표는 A-1, 동일인은 전체 genuine 기준)\n")
    A("| Threshold | TP | FN | FP | TN | FMR | FNMR | TAR | TNR | Balanced Acc. |")
    A("|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in ev["threshold_metrics"]:
        A(f"| {r['threshold']:.3f} | {r['TP']:,} | {r['FN']:,} | {r['FP']:,} | {r['TN']:,} | "
          f"{pct(r['FMR'], 6)} | {pct(r['FNMR'], 4)} | {pct(r['TAR'], 4)} | {pct(r['TNR'], 6)} | {pct(r['balanced_accuracy'], 4)} |")
    A("")
    A("### 7.2 ROC-AUC / EER / TAR@FMR\n")
    A("| 지표 | A-1 (대표 1장 쌍) | A-2 (전체 이미지 쌍) |")
    A("|---|---:|---:|")
    A(f"| ROC-AUC | {curves['auc_A1']:.6f} | {curves['auc_A2']:.6f} |")
    A(f"| EER | {pct(curves['eer_A1'], 4)} @ t={curves['eer_threshold_A1']:.4f} | "
      f"{pct(curves['eer_A2'], 4)} @ t={curves['eer_threshold_A2']:.4f} |")
    A(f"| TAR@FMR=0.1% | {pct(curves['TAR_at_FMR_0.1pct_A1'], 4)} @ t={curves['threshold_at_FMR_0.1pct_A1']} | "
      f"{pct(curves['TAR_at_FMR_0.1pct_A2'], 4)} @ t={curves['threshold_at_FMR_0.1pct_A2']} |")
    A(f"| TAR@FMR=0.01% | {pct(curves['TAR_at_FMR_0.01pct_A1'], 4)} @ t={curves['threshold_at_FMR_0.01pct_A1']} | "
      f"{pct(curves['TAR_at_FMR_0.01pct_A2'], 4)} @ t={curves['threshold_at_FMR_0.01pct_A2']} |")
    A(f"| TAR@FMR=0.001% | {pct(curves['TAR_at_FMR_0.001pct_A1'], 4)} @ t={curves['threshold_at_FMR_0.001pct_A1']} | "
      f"{pct(curves['TAR_at_FMR_0.001pct_A2'], 4)} @ t={curves['threshold_at_FMR_0.001pct_A2']} |")
    A("")
    A("### 7.3 목표 기준 민감도 (전체 데이터, 정확 카운트)\n")
    A("| Threshold | A-1 FP | A-1 FMR | A-2 FP | A-2 FMR | FNMR (전체 genuine) | TAR | 구분 |")
    A("|---:|---:|---:|---:|---:|---:|---:|---|")
    for t in (0.4, 0.414, CALIBRATED, 0.43, CONSERVATIVE):
        r = sw[round(t, 4)]
        note = {0.4: "현재", 0.414: "A-1 0.01% 경계", CALIBRATED: "C 보정 선택", 0.43: "권장안", CONSERVATIVE: "C 보수적 선택"}[t]
        A(f"| {t:.4f} | {r['A1_FP']:,} | {pct(r['A1_FMR'], 6)} | {r['A2_FP']:,} | {pct(r['A2_FMR'], 6)} | "
          f"{pct(r['FNMR'], 4)} | {pct(r['TAR'], 4)} | {note} |")
    A("")
    A(f"- A-1 기준 FMR≤0.01% 최소 임계값은 약 {curves['threshold_at_FMR_0.01pct_A1']} (0.001 단위 탐색), "
      f"A-2 전체 이미지 쌍 기준은 {curves['threshold_at_FMR_0.01pct_A2']}이다.")
    A(f"- 2자리 임계값 0.43에서 A-1 FMR {pct(s43['A1_FMR'], 6)} / A-2 FMR {pct(s43['A2_FMR'], 6)} / "
      f"FNMR {pct(s43['FNMR'], 4)}로 두 NIST 목표를 전체 데이터에서 동시에 충족한다.")
    A(f"- 반면 0.4892는 FMR이 매우 낮지만(A-2 {pct(scons['A2_FMR'], 6)}) FNMR이 {pct(scons['FNMR'], 4)}로 1%를 초과한다.\n")
    A("![Threshold analysis](../figures/threshold_analysis.png)\n")
    A("![Threshold comparison](../figures/threshold_comparison.png)\n")
    A("![ROC curve](../figures/roc_curve.png)\n")

    # 8
    A("## 8. Test 검증 (실험 C: 30% Calibration / 70% Test, seed 42)\n")
    A(f"- 분할: 인물 단위, Calibration {th['split']['calibration_identities']:,}명 / "
      f"Test {th['split']['test_identities']:,}명, 교집합 0(disjoint={th['split']['disjoint']})")
    A(f"- Calibration: 동일인 {th['split']['calibration_genuine_pairs']:,}쌍, 타인 {th['split']['calibration_impostor_pairs']:,}쌍")
    A(f"- Test: 동일인 {th['split']['test_genuine_pairs']:,}쌍, 타인 {th['split']['test_impostor_pairs']:,}쌍\n")
    A("### 8.1 Calibration에서 임계값 선정 (Test 보고 전 확정)\n")
    A("| 기준 | 선택 임계값 | Calibration FMR | Calibration FNMR | 비고 |")
    A("|---|---:|---:|---:|---|")
    A(f"| (1) FMR≤0.01% 최소 임계값 | {cal['t_fmr_0.01pct']:.4f} | {pct(cmetrics['t_fmr_0.01pct']['FMR'], 6)} | "
      f"{pct(cmetrics['t_fmr_0.01pct']['FNMR'])} | FP {cmetrics['t_fmr_0.01pct']['FP']}/{cmetrics['t_fmr_0.01pct']['impostor_pairs']:,} |")
    A(f"| (2) 그중 FNMR 최소 | {cal['t_fmr_0.01pct']:.4f} | {pct(cmetrics['t_fmr_0.01pct']['FMR'], 6)} | "
      f"{pct(cmetrics['t_fmr_0.01pct']['FNMR'])} | (1)과 동일 |")
    A(f"| (3) 보수적 FMR≤0.001% | {cal['t_fmr_0.001pct']:.4f} | {pct(cmetrics['t_fmr_0.001pct']['FMR'], 6)} | "
      f"{pct(cmetrics['t_fmr_0.001pct']['FNMR'])} | FP {cmetrics['t_fmr_0.001pct']['FP']} |")
    A(f"| (4) EER 임계값 | {cal['t_eer']:.4f} | {pct(cmetrics['t_eer']['FMR'])} | {pct(cmetrics['t_eer']['FNMR'])} | "
      f"Calibration EER {pct(cal['eer'])} |")
    A(f"| (5) FMR≤0.01% & FNMR≤1% 동시 만족 | **없음** | - | - | Calibration에서 동시 만족 구간 없음 "
      f"(feasible_interval={cal['feasible_interval_FMR0.01pct_and_FNMR1pct']}) |")
    A("")
    A("**중요:** Calibration 기준으로는 FMR≤0.01%와 FNMR≤1%를 동시에 만족하는 임계값 구간이 존재하지 않았다. "
      f"FMR 목표를 만족하는 최소 임계값 {cal['t_fmr_0.01pct']:.4f}에서 Calibration FNMR이 "
      f"{pct(cmetrics['t_fmr_0.01pct']['FNMR'])}로 1%를 초과했다. 이 사실을 명시하고 Test 결과를 본 뒤 임계값을 조정하지 않았다.\n")
    A("### 8.2 Test에 고정 적용한 결과 (재조정 없음)\n")
    A("| 후보 | Threshold | TP | FN | FP | TN | FMR | FNMR | TAR | NIST 두 목표 (Test) |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---:|---|")
    for name, label in (("t_fmr_0.01pct", "Cal FMR≤0.01%"),
                        ("t_fmr_0.001pct", "Cal 보수적"),
                        ("t_eer", "Cal EER"),
                        ("t_current", "현재 0.40")):
        m = tmetrics[name]
        met = "FMR 통과 / FNMR 통과" if (m["FMR"] <= TARGET_FMR and m["FNMR"] <= TARGET_FNMR) else \
              ("FMR 초과 / FNMR 통과" if m["FMR"] > TARGET_FMR and m["FNMR"] <= TARGET_FNMR else
               ("FMR 통과 / FNMR 초과" if m["FMR"] <= TARGET_FMR else "FMR 초과 / FNMR 초과"))
        A(f"| {label} | {m['threshold']:.4f} | {m['TP']:,} | {m['FN']:,} | {m['FP']:,} | {m['TN']:,} | "
          f"{pct(m['FMR'], 6)} | {pct(m['FNMR'])} | {pct(m['TAR'])} | {met} |")
    A("")
    A(f"- Test에서 FMR≤0.01% 최소 보정 임계값 {rec_test['threshold']:.4f}는 "
      f"**FMR {pct(rec_test['FMR'], 6)} (FP {rec_test['FP']:,}/{rec_test['impostor_pairs']:,})**, "
      f"**FNMR {pct(rec_test['FNMR'])}**로 Test 기준 두 목표를 동시에 충족했다.")
    A(f"- 현재 0.40은 Test에서 FMR {pct(current_test['FMR'], 6)}로 목표 0.01%를 초과했고 FNMR은 {pct(current_test['FNMR'])}였다.")
    A(f"- 보수적 {cons_test['threshold']:.4f}는 FMR {pct(cons_test['FMR'], 6)}로 통과했으나 "
      f"FNMR {pct(cons_test['FNMR'])}로 1%를 초과했다.")
    A(f"- Calibration과 Test의 FNMR 차이(0.4201에서 {pct(split_d['cal_fnmr_0.4201'])} vs {pct(split_d['test_fnmr_0.4201'])})는 "
      "분할 불균형에 기인한다. 이미지 20장 초과 인물 "
      f"{split_d['heavy_identity_count']}명이 Calibration 동일인 쌍의 {pct(split_d['heavy_share_cal_pairs'], 1)}, "
      f"Test 동일인 쌍의 {pct(split_d['heavy_share_test_pairs'], 1)}를 차지했다. "
      f"이들을 제외하면 0.4201 FNMR은 Calibration {pct(split_d['small_cal_fnmr_0.4201'])} vs "
      f"Test {pct(split_d['small_test_fnmr_0.4201'])}로 차이가 크게 줄어든다. "
      "따라서 인물 단위 분할에서도 다사진 인물의 쌍 가중치가 커지는 한계가 있다.\n")
    A("### 8.3 다사진 인물 영향 (실험 A)\n")
    A(f"- 전체 동일인 쌍 {multi['total_pairs']:,} 중 상위 10명이 {pct(multi['top_shares']['10'], 2)}, "
      f"상위 20명이 {pct(multi['top_shares']['20'], 2)}를 차지한다.")
    A(f"- 쌍 가중 평균 유사도 {g['mean']:.4f} vs 인물별 평균의 평균(매크로) {g['person_macro_mean']:.4f}; "
      f"쌍 가중 FNMR(0.40) {pct(g['pair_weighted_fnmr_current'])} vs 인물 매크로 FNMR {pct(g['person_macro_fnmr_current'])}.")
    A("")
    A("| 유효 이미지 수 구간 | 인물 수 | 동일인 쌍 수 | 쌍 가중 평균 유사도 | FNMR@0.40 |")
    A("|---|---:|---:|---:|---:|")
    for b in multi["buckets"]:
        A(f"| {b['range']}장 | {b['identities']} | {b['pairs']:,} | {b['mean_sim']:.4f} | {pct(b['fnmr_at_0.40'], 3)} |")
    A("")

    # 9
    A("## 9. NIST 목표 충족 여부\n")
    A("기준: NIST SP 800-63A-4 1:1 비교 관점의 **목표 수치** FMR ≤ 0.01%(1e-4), FNMR ≤ 1%(1e-2). "
      "아래 판정은 LFW에서의 비교이며 NIST 인증·적합성 선언이 아니다.\n")
    A("| 설정 | 평가 데이터 | FMR (목표 ≤0.01%) | FNMR (목표 ≤1%) | 판정 |")
    A("|---|---|---:|---:|---|")
    rows = [
        ("현재 0.40", "A-1 대표 쌍", cur["FMR"], cur["FNMR"]),
        ("현재 0.40", "A-2 전체 이미지 쌍", a2s["fmr_current"], cur["FNMR"]),
        ("현재 0.40", "Test(실험 C)", current_test["FMR"], current_test["FNMR"]),
        ("Cal 보정 0.4201", "Calibration", cmetrics["t_fmr_0.01pct"]["FMR"], cmetrics["t_fmr_0.01pct"]["FNMR"]),
        ("Cal 보정 0.4201", "Test(실험 C)", rec_test["FMR"], rec_test["FNMR"]),
        ("Cal 보정 0.4201", "A-2 전체 이미지 쌍", s4201["A2_FMR"], s4201["FNMR"]),
        ("Cal 보수 0.4892", "Test(실험 C)", cons_test["FMR"], cons_test["FNMR"]),
        ("권장 0.43", "A-1 대표 쌍", s43["A1_FMR"], s43["FNMR"]),
        ("권장 0.43", "A-2 전체 이미지 쌍", s43["A2_FMR"], s43["FNMR"]),
    ]
    for label, ds, fmr, fnmr in rows:
        okf = fmr <= TARGET_FMR
        okn = fnmr <= TARGET_FNMR
        verdict = "두 목표 충족" if (okf and okn) else ("FMR 미달" if not okf else "FNMR 미달")
        A(f"| {label} | {ds} | {pct(fmr, 6)} {'✅' if okf else '❌'} | {pct(fnmr)} {'✅' if okn else '❌'} | {verdict} |")
    A("")
    A("- 현재 0.40은 **NIST 1:1 목표 미달**이다(FMR 초과). 데이터셋 관측값은 A-1 0.0181%, A-2 0.0279%, Test 0.0179%이다.")
    A(f"- Calibration에서 선택된 {CALIBRATED}는 **Calibration에서는 동시 충족 임계값이 없었고**, "
      "Test(대표 1장 쌍 기준)에서는 두 목표를 충족했지만, A-2 전체 이미지 쌍 기준 FMR "
      f"{pct(s4201['A2_FMR'], 6)}로 목표를 초과한다.")
    A(f"- **권장 0.43**은 전체 데이터(A-1/A-2)에서 FMR {pct(s43['A1_FMR'], 6)}/{pct(s43['A2_FMR'], 6)}, "
      f"FNMR {pct(s43['FNMR'])}로 두 목표를 동시에 충족한다. 단, LFW 내부 결과이며 실서비스 충족 선언이 아니다.\n")

    # 10
    A("## 10. 통계 신뢰도·한계\n")
    A("### 10.1 세 가지 수준 구분\n")
    A("1. **데이터셋 관측 FMR 달성**: LFW 표본에서 실제로 센 FP/비교 횟수 비율(예: 현재 0.40 A-1 2,991/16,522,626 = 0.018102%).")
    A("2. **통계적 뒷받침**: 동일 LFW 분포 내 불확실성 구간(Clopper-Pearson 참고값, 인물 단위 cluster bootstrap). "
      "LFW 밖의 모집단으로 일반화를 보장하지 않는다.")
    A("3. **실서비스 입증**: 아직 없음. 한국 고령층·조명·카메라·자세·안경·누운 자세·원거리 등 실제 환경 데이터와 "
      "실제 참여자 웹캠 검증(실험 F 도구로 수행 필요)이 필요하다.\n")
    A("### 10.2 Test 분할 신뢰도 (인물 단위 분할, Test 고유 인물 4,024명)\n")
    A("| 임계값 | 비교 횟수 | FP | 관측 FMR | 95% CI (Clopper-Pearson, 쌍 독립 가정 참고) | 단측 95% 상한(참고) |")
    A("|---:|---:|---:|---:|---|---:|")
    for key, label in (("test_at_t_fmr_0.01pct", "Cal FMR≤0.01% 선택"),
                       ("test_at_current", "현재"),
                       ("test_at_t_fmr_0.001pct", "보수적")):
        c = conf[key]
        A(f"| {c['threshold']:.4f} ({label}) | {c['impostor_pairs']:,} | {c['observed_fp']:,} | "
          f"{pct(c['observed_fmr'], 6)} | {pct(c['cp95_two_sided_low'], 6)} ~ {pct(c['cp95_two_sided_high'], 6)} | "
          f"{pct(c['one_sided_95_upper_independence'], 6)} |")
    A("")
    A("- Clopper-Pearson 구간은 비교 쌍의 독립성을 가정한 **참고값**이다. 같은 인물이 여러 쌍에 등장하는 "
      "쌍별(dyadic) 의존성을 반영하지 못한다.")
    A("- 인물 단위 cluster bootstrap (B=1,000; 인물을 복원추출해 그 인물들의 쌍에 대한 FMR 재계산):")
    for key, label in (("cluster_bootstrap_test_at_t_fmr", "Test @0.4201"),
                       ("cluster_bootstrap_test_at_current", "Test @0.40")):
        b = conf[key]
        A(f"  - {label}: FP 인물쌍 {b['fp_identity_pairs']:,}개, 평균 {pct(b['mean'], 6)}, "
          f"95% percentile 구간 {pct(b['p2.5'], 6)} ~ {pct(b['p97.5'], 6)}")
    A(f"- 0건 오류 시 참고: 95% 단측 상한을 0.01%로 두려면 독립 비교가 약 "
      f"{conf['test_at_t_fmr_0.01pct']['pairs_for_rule_of_3_at_0.01pct']:,}회 필요(rule of three 3/n). "
      f"본 Test의 {conf['test_at_t_fmr_0.01pct']['impostor_pairs']:,}쌍은 이보다 많지만, 쌍 독립 가정 하의 계산이다. "
      f"인물 수준 rule of three(3/{conf['test_at_t_fmr_0.01pct']['unique_identities']:,})는 "
      f"{pct(conf['test_at_t_fmr_0.01pct']['cluster_level_rule_of_3_using_identities'])}로 훨씬 크다. "
      "0건 관측을 근거로 0.01% 상한을 주장하지 않으며, 로그 그래프에서 0건을 임의 오류율로 표시하지도 않는다.")
    A("")
    A("### 10.3 한계\n")
    A("- LFW는 주로 유명인 사진(250×250 얼굴 중심 크롭)으로, 한국 고령층·복지 서비스 이용자·실제 웹캠 화질/자세/조명 분포와 다르다. "
      "**LFW 결과를 한국 고령층 실서비스 성능으로 일반화하지 않는다.**")
    A("- 인구통계(연령·성별·인종)별 성능 분석은 이번 범위에 포함되지 않았고, 얼굴 가림·마스크·안경·누운 자세 등의 실제 분포도 반영되지 않았다.")
    A("- 동일인 쌍은 다사진 인물(상위 10명이 83% 이상)에 크게 가중되며, 인물 매크로 FNMR은 쌍 가중치보다 훨씬 높다. "
      "Calibration/Test FNMR 차이도 다사진 인물 구성 차이에서 비롯된다.")
    A("- LFW에는 동일·유사 사진이 서로 다른 이름으로 존재하거나 라벨 오류로 보이는 사례가 있다(실험 D). "
      "이를 삭제하지 않고 그대로 집계했으며, 이는 FMR을 보수적으로(나쁘게) 만들 수 있다.")
    A("- 타인 A-2의 87,307,271쌍은 독립 표본이 아니며, 인물·사진 간 의존성이 있다. percentile은 1e-4 폭 히스토그램 근사이고 "
      "주요 임계값 FMR은 정확 카운트다.")
    A("- 실험 E는 LFW 정지영상에 인위적 변형을 가한 스트레스 테스트이며, 동일 사진 15회 반복 등을 실제 영상 검증으로 주장하지 않는다.")
    A("- 실험 F의 실제 참여자 웹캠 세션 결과는 아직 없다. 도구의 로직은 LFW 정지영상 2명으로 헤드리스 검증했을 뿐이며, "
      "실물 검증 결과를 생성·주장하지 않는다.\n")

    A("### 10.4 실험 E: 영상 조건 강건성 (인위적 변형 스트레스 테스트)\n")
    A("- 대상: 유효 이미지 4장 이상 610명 중 seed 42로 300명 선정. 등록은 앞 1~3장(단일=첫 1장, "
      "다중=최대 3장·최대 유사도 집계), 검증은 등록과 겹치지 않는 4번째 이미지 1장이다.")
    A("- 조건: 원본 외 7개 인위적 변형(웹캠 유사 320×240 JPEG Q70, 64×64 저해상도, JPEG Q40, 어둡게 ×0.6, "
      "밝게 ×1.3, 약한 블러, 좌우반전). **모두 LFW 정지영상에 변환을 가한 강건성 스트레스 테스트이며 실제 웹캠·실환경 검증이 아니다.**")
    rob_rows = list(csv.DictReader(open(RESULTS_DIR / "robustness_results.csv", encoding="utf-8")))
    ridx = {(r["condition"], r["template_mode"], r["threshold_name"]): r for r in rob_rows}
    detected = sorted({int(r["detected"]) for r in rob_rows})
    n_probe = int(rob_rows[0]["n_probes"])
    n_imp_e = int(rob_rows[0]["impostor_pairs"])
    A(f"- 결과: 8개 조건 × 2개 템플릿에서 probe 검출 {detected[0] if len(detected) == 1 else detected}/{n_probe}. "
      f"아래 표는 현재 임계값 0.40 기준이며, 타인 비교는 조건·템플릿별 {n_imp_e:,}쌍이다. "
      "다른 임계값(0.4201, 0.4892) 결과는 `develop/faceid/benchmark/results/robustness_results.csv`에 있다.\n")
    cond_ko = {
        "original": "원본", "webcam_like_320x240_jpeg70": "웹캠 유사 320×240 JPEG Q70",
        "lowres_64": "저해상도 64×64", "jpeg_q40": "JPEG Q40", "dark_0.6": "어둡게 ×0.6",
        "bright_1.3": "밝게 ×1.3", "blur_weak": "약한 블러", "flip": "좌우반전",
    }
    A("| 조건 | 단일 평균 유사도 | 단일 FNMR | 단일 FMR | 다중 평균 유사도 | 다중 FNMR | 다중 FMR |")
    A("|---|---:|---:|---:|---:|---:|---:|")
    for c in rob["conditions"]:
        rs = ridx[(c, "single", "current_0.40")]
        rm = ridx[(c, "multi_up_to_3", "current_0.40")]
        A(f"| {cond_ko.get(c, c)} | {float(rs['genuine_mean']):.4f} | {pct(float(rs['FNMR']), 2)} | "
          f"{pct(float(rs['FMR']), 4)} | {float(rm['genuine_mean']):.4f} | {pct(float(rm['FNMR']), 2)} | "
          f"{pct(float(rm['FMR']), 4)} |")
    A("")
    rw_s = ridx[("webcam_like_320x240_jpeg70", "single", "current_0.40")]
    rw_m = ridx[("webcam_like_320x240_jpeg70", "multi_up_to_3", "current_0.40")]
    A(f"- 해상도·압축 열화(웹캠 유사 조건)에서 단일 템플릿 FNMR은 {pct(float(rw_s['FNMR']), 2)}, "
      f"다중 템플릿 FNMR은 {pct(float(rw_m['FNMR']), 2)}로 다중 템플릿의 최대 유사도 집계가 거부를 줄였다. "
      f"반면 같은 조건 FMR은 단일 {pct(float(rw_s['FMR']), 4)}, 다중 {pct(float(rw_m['FMR']), 4)}로 "
      "다중 템플릿에서 오히려 높아졌다(최대 유사도 집계의 기대 효과). 따라서 다중 템플릿 사용 시에는 "
      "임계값을 별도로 검증·상향해야 한다.")
    A("- 이 실험은 인위적 변형에 대한 상대적 경향만 보여 주며, 실제 고령층·조명·카메라·각도·안경·마스크 환경의 성능 근거가 아니다. "
      f"또한 각 조건의 타인 쌍 {n_imp_e:,}개는 독립 표본이 아니므로 FMR 수치를 정밀한 오류율 추정으로 해석하지 않는다.\n")
    A("![Robustness](../figures/robustness.png)\n")

    # 11
    A("## 11. 어려운 타인 사례 (실험 D)\n")
    A("### 11.1 타인(impostor) 유사도 분포 (A-2 전체 이미지 쌍, 87,307,271쌍)\n")
    A("| 통계량 | 값 |")
    A("|---|---:|")
    A(f"| 평균 | {a2s['mean']:.4f} |")
    A(f"| 표준편차 | {a2s['std']:.4f} |")
    A(f"| 최댓값 | {a2s['max']:.4f} |")
    for q in ("p50", "p90", "p95", "p99", "p99.9", "p99.99"):
        A(f"| {q} | {a2s['percentiles'][q]:.4f} |")
    A(f"| 임계값 0.40 초과 타인 쌍 | {a2s['count_ge_current']:,} ({pct(a2s['fmr_current'], 6)}) |")
    A(f"| 임계값 0.43 초과 타인 쌍 | {s43['A2_FP']:,} ({pct(s43['A2_FMR'], 6)}) |")
    A(f"| 상위 100타인 쌍의 고유 인물 수 | {ev['hard_negatives']['distinct_identities_in_top100']}명 |")
    A(f"| 상위 100쌍에서 한 인물 최대 등장 | {ev['hard_negatives']['max_pairs_per_identity_in_top100']}회 |")
    A("")
    A("상위 100쌍은 특정 인물(예: " +
      ", ".join(f"{x['person_id']} {x['count']}회" for x in ev["hard_negatives"]["top_identities_in_top100"][:4]) +
      ")에 집중되어 있다. 상위 100쌍 중 상위 10쌍은 다음과 같다.\n")
    A("| 순위 | 유사도 | 인물 A | 인물 B |")
    A("|---:|---:|---|---|")
    for r in hard["hard_negative_top10"]:
        A(f"| {r['rank']} | {float(r['score']):.6f} | {r['person_a']} | {r['person_b']} |")
    A("")
    A(f"유사도 1.000000에 가까운 쌍(A-2 최댓값 {a2s['max']:.4f})은 동일 사진 중복 또는 라벨 오류 가능성을 시사한다. "
      "가족·쌍둥이 관계로 단정하지 않으며, 원본 인물 이름은 사용하지 않는다.\n")
    A("### 11.2 어려운 동일인(true match) 하위 100쌍\n")
    A(f"- 하위 100쌍은 {hard['hard_positive_distinct_identities']}명에게 집중되었고, "
      f"{hard['hard_positive_negative_scores']}쌍은 유사도가 음수였다. 라벨 오류 또는 극단적 사진 차이 가능성이 있다.")
    A("- 주요 인물: " + ", ".join(f"{p} {c}회" for p, c in hard["hard_positive_top_identities"][:6]))
    A("")
    A("| 순위 | 유사도 | 인물 A | 인물 B |")
    A("|---:|---:|---|---|")
    for r in hard["hard_positive_lowest10"]:
        A(f"| {r['rank']} | {float(r['score']):.6f} | {r['person_a']} | {r['person_b']} |")
    A("")
    A("동일인 쌍이므로 인물 A와 B가 같은 익명 ID로 표시된다. 하위 10쌍은 모두 P5660의 서로 다른 이미지 조합이며, "
      "특정 인물의 이미지 품질·라벨 문제가 전체 하위 꼬리를 지배하는 예시다. "
      "이 쌍들은 삭제하지 않았으며, 동일인 쌍 전체의 꼬리로 포함되어 FNMR에 반영된다.\n")

    # 12
    A("## 12. 웹캠 검증 도구 사용법 (실험 F)\n")
    A("```cmd\npython develop\\faceid\\benchmark\\webcam_test.py\n:: 브라우저에서 http://localhost:8010 접속\n```\n")
    A("1. **동의**: 화면 상단 동의 체크박스를 선택한다(서버 API도 `consent:true` 없으면 등록·세션 시작을 거부).")
    A("2. **카메라 켜기 → 사진 촬영**: 참여자당 1~3장 촬영(익명 ID `B001`… 자동 부여, 실명 입력 금지).")
    A("3. **참여자 등록**: 사진은 메모리에서 처리되고 원본은 저장하지 않으며 128-d 임베딩만 저장한다. "
      "품질 미달(얼굴 너무 작음·너무 어두움/밝음·블러) 사진은 제외 사유와 함께 건너뛴다.")
    A("4. **세션 시작**: 앞에 선 참여자(정답)와 조건(일반 조명/어두움/안경/측면/거리/앉음/누움)을 고르고 5초(25프레임) 기록한다. "
      "유효 얼굴 프레임만 각 참여자의 **독립 버퍼**(window 15)에 들어가며, 미검출 3프레임 연속 시 버퍼를 초기화한다.")
    A("5. **실시간 표시·비교**: 본인 점수와 판정을 현재 0.40과 추천 0.43(실험 C 보정 결과 로드, 없으면 0.40)으로 각각 표시하고, "
      "다른 모든 참여자에 대해서도 독립 버퍼로 타인 검증을 수행한다.")
    A("6. **세션 종료 및 기록**: 세션 단위로 CSV(`develop/faceid/benchmark/webcam_data/results.csv`)에 자동 기록되며 "
      "화면에서 **CSV 다운로드**, **전체 테스트 데이터 삭제**가 가능하다.\n")
    A("**상태 구분(별도 기록)**:")
    A("- `no_face` (미검출): 얼굴이 한 번도 검출되지 않아 유효 프레임 0")
    A("- `quality_insufficient` (품질불충족): 검출은 되었으나 품질 게이트를 통과한 프레임 0")
    A("- `abstain` (판단유보): 유효 프레임이 8개 미만")
    A("- `admin_review` (관리자확인): 유효 8개 이상이지만 현재·추천 임계값 판정이 서로 엇갈림")
    A("- `match`/`no_match`(본인), `false_accept`/`rejected`(타인), `collecting`(수집 중)")
    A("")
    A("**세션 단위 FAR/FRR**: `/api/stats`에서 결정 세션만 기준(특수 상태 제외)과 전체 세션 기준(특수 상태를 미통과로 계산)을 "
      "모두 제공하며, 상태별·조건별 카운트도 기록한다. "
      "**주의: 로컬 웹캠 실사용 검증은 아직 수행되지 않았다.** 헤드리스 테스트는 LFW 정지영상 2명과 합성 점수로 로직만 확인한 것이며, "
      "실제 참여자·웹캠 실물 검증 결과로 사용할 수 없다. 2명 이상 등록해야 타인 검증이 의미가 있고, "
      "실제 평가는 3~5명 이상·참여자별 3장·조건별 반복 세션으로 수행하는 것을 권장한다.\n")

    # 13
    A("## 13. 권장 임계값\n")
    A("- **적용·권장: 0.43** (LFW 전체 데이터 기준). 서비스 기본값 `SIM_THRESHOLD`를 0.43으로 적용했으며, 실서비스 운영 전 실제 환경 검증이 필요하다.")
    A(f"- 근거: 0.43에서 A-1 FMR {pct(s43['A1_FMR'], 6)}, A-2 FMR {pct(s43['A2_FMR'], 6)}, "
      f"전체 genuine FNMR {pct(s43['FNMR'])}로 NIST 목표 두 개를 동시에 충족한다. "
      "이는 전체 A-1/A-2 분포에서 유도한 값이며 실험 C의 Test를 보고 조정한 값이 아니다.")
    A(f"- Calibration 선택값 {CALIBRATED}는 Test(대표 1장 쌍)에서는 두 목표를 충족했지만 A-2 전체 이미지 쌍 FMR이 "
      f"{pct(s4201['A2_FMR'], 6)}로 0.01%를 초과한다. 보수적 {CONSERVATIVE}는 FMR이 매우 낮은 대신 "
      f"Test FNMR {pct(cons_test['FNMR'])}로 사용자 거부가 커진다.")
    A("- 기존 0.40은 FMR 목표 미달이므로 유지 시 오수락 위험이 목표보다 크다. 다만 LFW는 한국 고령층 실서비스 분포가 아니므로 "
      "0.43도 실험 F 웹캠 도구와 실제 참여자 데이터로 검증한 뒤 최종 확정해야 한다.\n")

    # 14
    A("## 14. 발표 핵심 3줄\n")
    A(f"1. **LFW 5,749명·13,233장 실측에서 현재 0.40은 FMR {pct(cur['FMR'], 3)}(대표 1장 쌍)/"
      f"{pct(a2s['fmr_current'], 3)}(전체 이미지 쌍)로 NIST 1:1 목표 0.01%를 초과했고, FNMR은 "
      f"{pct(cur['FNMR'], 2)}로 목표 1%를 충족했다.**")
    A(f"2. **인물 단위 30/70 분리 검증에서 Calibration에는 동시 충족 임계값이 없었지만, Calibration 선택 0.4201은 "
      f"Test에서 FMR {pct(rec_test['FMR'], 4)}·FNMR {pct(rec_test['FNMR'], 2)}로 두 목표를 동시에 충족했고, "
      f"전체 이미지 쌍까지 보수적으로 보면 0.43(FMR {pct(s43['A2_FMR'], 4)}·FNMR {pct(s43['FNMR'], 2)})을 권장한다.**")
    A("3. **LFW 결과는 한국 고령층 실서비스 성능 입증이 아니며, 동의·익명 ID·원본 미저장을 갖춘 실험 F 웹캠 도구로 "
      "실제 참여자 검증을 수행해야 한다.**\n")

    # appendix
    A("## 부록: 산출물 및 재현\n")
    A("```cmd\npython develop\\faceid\\benchmark\\run_all.py\n:: 또는 개별 실행: download_dataset.py → extract_embeddings.py → "
      "evaluate.py → analyze_thresholds.py → robustness.py → generate_report.py\n"
      ":: 웹캠 검증 도구: python develop\\faceid\\benchmark\\webcam_test.py\n```\n")
    A("- `develop/faceid/benchmark/results/summary.json`: 전체 결과 통합 요약")
    A("- `develop/faceid/benchmark/results/threshold_metrics.csv`: 실험 B 지정 임계값 표")
    A("- `develop/faceid/benchmark/results/genuine_scores.npy`: 동일인 242,257쌍 유사도")
    A("- `develop/faceid/benchmark/results/impostor_scores.npz`: A-1 타인 점수(float16, 16,522,626쌍) + A-2 히스토그램")
    A("- `develop/faceid/benchmark/results/hard_negative_pairs.csv`: 어려운 타인/동일인 상·하위 100쌍")
    A("- `develop/faceid/benchmark/results/robustness_results.csv`: 실험 E 전체 조건·템플릿·임계값 결과")
    A("- `develop/faceid/benchmark/results/summary_thresholds.json`, `calibration_test_metrics.csv`, `genuine_per_person.csv`: 실험 C·A 상세")
    A("- `develop/faceid/benchmark/results/benchmark_report.md`: 본 보고서")
    A("- `develop/faceid/benchmark/figures/*.png`(300 DPI) 및 `*.svg`: 그래프 5종")
    A("- `develop/faceid/benchmark/webcam_test.py`, `develop/faceid/benchmark/templates/webcam_bench.html`: 실험 F 도구\n")
    return "\n".join(L)


def main() -> int:
    t0 = time.time()
    ensure_dirs()
    print("[1] loading artifacts ...")
    ev, th, rob, meta, gen, imp1, a2_hist = load_inputs()
    n_imp2 = ev["impostor_A2_all_image_pairs"]["count"]

    # consolidate sensitivity lookup, with fallback for older summary_eval
    sens = {round(float(r["threshold"]), 4): r for r in ev.get("threshold_sensitivity", [])}
    if 0.4 not in sens:
        cur = ev["current_threshold_metrics"]
        sens[0.4] = {
            "threshold": 0.4,
            "A1_FP": cur["FP"], "A1_FMR": cur["FMR"],
            "A2_FP": ev["impostor_A2_all_image_pairs"]["count_ge_current"],
            "A2_FMR": ev["impostor_A2_all_image_pairs"]["fmr_current"],
            "FN": cur["FN"], "FNMR": cur["FNMR"], "TAR": cur["TAR"],
        }
    if 0.43 not in sens or CALIBRATED not in sens or CONSERVATIVE not in sens:
        raise RuntimeError("summary_eval.json missing threshold_sensitivity key thresholds; rerun evaluate.py")

    # sizes / counts from cache
    status = np.load(CACHE_DIR / "embeddings_status.npy")
    nfaces = np.load(CACHE_DIR / "embeddings_nfaces.npy")
    tms = np.load(CACHE_DIR / "embeddings_time_ms.npy")
    sizes = {
        "n_valid": int((status == 1).sum()),
        "no_face": int((status == 2).sum()),
        "errors": int((status == 3).sum()),
        "multi_face": int((nfaces >= 2).sum()),
        "avg_ms": float(tms.mean()),
        "total_infer_s": float(tms.sum() / 1000.0),
        "ips": float(len(tms) / max(tms.sum() / 1000.0, 1e-9)),
        "archive_mb": float(LFW_ARCHIVE.stat().st_size / 1e6) if LFW_ARCHIVE.exists() else 0.0,
    }
    env = {
        "os": f"{platform.system()} {platform.release()}",
        "python": platform.python_version(),
        "cpus": os.cpu_count() or 1,
        "cv2": cv2.__version__,
        "numpy": np.__version__,
        "scipy": scipy.__version__,
        "sklearn": sklearn.__version__,
        "matplotlib": matplotlib.__version__,
        "flask": importlib.metadata.version("flask"),
    }
    print("[2] diagnostics ...")
    split_d = split_diagnostics(ev, th)
    multi = genuine_multi_image_stats()
    hard = hard_pair_details()

    print("[3] figures ...")
    fig_similarity_distribution(ev, gen, imp1, a2_hist, n_imp2)
    fig_roc_curve(ev, gen, imp1, a2_hist, n_imp2)
    fig_threshold_analysis(ev, gen, imp1, a2_hist, n_imp2)
    fig_threshold_comparison(ev)
    fig_robustness(rob)

    print("[4] writing summary.json ...")
    rec = sens[0.43]
    cal_test = th["test"]["metrics"]
    summary = {
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "disclaimer": "LFW offline benchmark; not a NIST certification and not proof of real-world / Korean elderly service performance.",
        "dataset": {
            **ev["dataset"],
            "source": "LFW (Labeled Faces in the Wild), https://ndownloader.figshare.com/files/5976018",
            "sha256": "055f7d9c632d7370e6fb4afc7468d40f970c34a80d4c6f50ffec63f5a8d536c0",
            "valid_embeddings": sizes["n_valid"], "no_face": sizes["no_face"],
            "errors": sizes["errors"], "multiple_faces": sizes["multi_face"],
        },
        "environment": env,
        "model_pipeline": meta.get("config", {}),
        "current_threshold": CURRENT_THRESHOLD,
        "targets": {"FMR_max": TARGET_FMR, "FNMR_max": TARGET_FNMR,
                    "reference": "NIST SP 800-63A-4 1:1 comparison targets (not certification)"},
        "experiment_A_B_D": {
            "genuine": ev["genuine"],
            "impostor_A1_representative": ev["impostor_A1_representative"],
            "impostor_A2_all_image_pairs": ev["impostor_A2_all_image_pairs"],
            "threshold_metrics": ev["threshold_metrics"],
            "threshold_sensitivity": ev["threshold_sensitivity"],
            "curves": ev["curves"],
            "current_threshold_metrics": ev["current_threshold_metrics"],
            "hard_negatives": ev["hard_negatives"],
            "hard_pair_details": hard,
            "multi_image_analysis": multi,
            "cosine_equivalence_max_abs_diff": ev["cosine_equivalence_max_abs_diff"],
        },
        "experiment_C_thresholds": th,
        "split_diagnostics": split_d,
        "experiment_E_robustness": {
            **rob,
            "note": rob.get("note", "Artificial transforms on LFW stills; stress test only, not real-world validation."),
        },
        "experiment_F_webcam_tool": {
            "script": "develop/faceid/benchmark/webcam_test.py",
            "template": "develop/faceid/benchmark/templates/webcam_bench.html",
            "status": "implemented and headless logic-tested; no live human webcam validation results were generated",
            "separate_statuses": ["no_face", "quality_insufficient", "abstain", "admin_review", "match",
                                  "no_match", "false_accept", "rejected", "collecting"],
            "session_logic": {"window": 15, "min_samples": 8, "pass_ratio": 0.70,
                              "consecutive_miss_reset": 3, "independent_buffers_per_participant": True},
        },
        "recommendation": {
            "threshold": 0.43,
            "calibration_selected_threshold": CALIBRATED,
            "conservative_calibration_threshold": CONSERVATIVE,
            "A1_FMR": rec["A1_FMR"], "A2_FMR": rec["A2_FMR"], "FNMR": rec["FNMR"],
            "calibration_test_metrics_at_0.4201": cal_test["t_fmr_0.01pct"],
            "test_both_targets_met_at_0.4201": th["test"]["targets_met"]["t_fmr_0.01pct"]["both"],
            "note": "0.43 is derived from full-dataset A-1/A-2 distribution, not tuned on Experiment C Test. "
                    "Service default SIM_THRESHOLD was set to 0.43; validate with Experiment F on real users in the actual environment.",
        },
        "artifacts": {
            "report": "develop/faceid/benchmark/results/benchmark_report.md",
            "threshold_metrics_csv": "develop/faceid/benchmark/results/threshold_metrics.csv",
            "genuine_scores": "develop/faceid/benchmark/results/genuine_scores.npy",
            "impostor_scores": "develop/faceid/benchmark/results/impostor_scores.npz",
            "hard_negative_pairs_csv": "develop/faceid/benchmark/results/hard_negative_pairs.csv",
            "robustness_results_csv": "develop/faceid/benchmark/results/robustness_results.csv",
            "calibration_test_metrics_csv": "develop/faceid/benchmark/results/calibration_test_metrics.csv",
            "genuine_per_person_csv": "develop/faceid/benchmark/results/genuine_per_person.csv",
            "figures": [f"develop/faceid/benchmark/figures/{n}.png|.svg" for n in (
                "similarity_distribution", "roc_curve", "threshold_analysis",
                "threshold_comparison", "robustness")],
        },
    }
    (RESULTS_DIR / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    print("[5] writing Korean report ...")
    report = build_report(ev, th, rob, meta, gen, imp1, a2_hist, split_d, multi, hard, sens, env, sizes)
    (RESULTS_DIR / "benchmark_report.md").write_text(report, encoding="utf-8")
    print(f"[done] {time.time() - t0:.1f}s")
    print(f"  {RESULTS_DIR / 'summary.json'}")
    print(f"  {RESULTS_DIR / 'benchmark_report.md'}")
    print(f"  {FIGURES_DIR} (5 PNG + 5 SVG)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
