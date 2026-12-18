"""Run the full LFW benchmark pipeline end-to-end.

Usage: python develop/faceid/benchmark/run_all.py
       python develop/faceid/benchmark/run_all.py --skip-download
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import time
from pathlib import Path

BENCH = Path(__file__).resolve().parent
PY = sys.executable

STEPS = [
    ("download_dataset.py", "download + verify + index LFW"),
    ("extract_embeddings.py", "extract 128-d embeddings (YuNet + SFace, resumable)"),
    ("evaluate.py", "Experiment A/B/D: current threshold, sweep, hard negatives"),
    ("analyze_thresholds.py", "Experiment C: calibration/test split + confidence"),
    ("robustness.py", "Experiment E: robustness + single vs multi template"),
    ("generate_report.py", "Figures + Korean report"),
]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-download", action="store_true")
    args = ap.parse_args()

    t0 = time.time()
    for i, (script, desc) in enumerate(STEPS, 1):
        if args.skip_download and script == "download_dataset.py":
            continue
        print(f"\n===== [{i}/{len(STEPS)}] {script} — {desc} =====", flush=True)
        r = subprocess.run([PY, str(BENCH / script)], cwd=str(BENCH.parent))
        if r.returncode != 0:
            print(f"[run_all] step failed: {script} (exit {r.returncode})")
            return r.returncode
    print(f"\n[run_all] done in {time.time() - t0:.0f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
