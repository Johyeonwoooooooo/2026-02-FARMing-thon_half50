"""Webcam vs photo identity check + performance stats.

English output only (safe for Windows cmd / cp949 console).

Usage (from project root):
    python develop\\faceid\\scripts\\webcam_test.py
    python develop\\faceid\\scripts\\webcam_test.py --photo develop\\faceid\\photos\\me.jpg
    python develop\\faceid\\scripts\\webcam_test.py --camera 1
    python develop\\faceid\\scripts\\webcam_test.py --threshold 0.45
    python develop\\faceid\\scripts\\webcam_test.py --no-window          (stats only, no window)

Keys (in window):
    q / ESC : quit and print stats
    r       : reset records
    s       : save current frame to test_out/

--camera also accepts a video file path for testing without a webcam.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from faceid import FaceEngine, Gallery, VideoMatcher, load_image  # noqa: E402
from faceid.core import SIM_THRESHOLD  # noqa: E402

DEFAULT_PHOTO = ROOT / "photos" / "me.jpg"
OUT_DIR = ROOT / "test_out"

COLORS = {
    "match": (60, 200, 90),      # green
    "no_match": (60, 60, 220),   # red
    "no_face": (160, 160, 160),  # gray
    "collecting": (60, 180, 230),  # yellow
}

# Short labels shown on the video window
LABELS = {
    "match": "SAME PERSON",
    "no_match": "NOT THE SAME",
    "no_face": "NO FACE",
    "collecting": "CHECKING...",
}


def parse_source(value: str):
    """Camera index -> (int, DSHOW on Windows); file path -> (path, auto)."""
    if value.isdigit():
        return int(value), cv2.CAP_DSHOW
    return value, cv2.CAP_ANY


def main() -> int:
    ap = argparse.ArgumentParser(description="Webcam vs photo identity test")
    ap.add_argument("--photo", default=str(DEFAULT_PHOTO), help="reference photo path")
    ap.add_argument("--camera", default="0", help="camera index (0,1,...) or video file path")
    ap.add_argument("--threshold", type=float, default=SIM_THRESHOLD, help=f"same-person threshold (default {SIM_THRESHOLD})")
    ap.add_argument("--width", type=int, default=960, help="window width")
    ap.add_argument("--no-window", action="store_true", help="print stats only, no window")
    args = ap.parse_args()

    photo_path = Path(args.photo)
    if not photo_path.exists():
        print(f"[ERROR] Photo not found: {photo_path}")
        print("        Put your photo at photos\\me.jpg or pass --photo <path>")
        return 2

    engine = FaceEngine()

    try:
        ref_img = load_image(photo_path)
    except ValueError as e:
        print(f"[ERROR] Cannot open photo: {e}")
        return 2

    ref_emb, ref_face = engine.embed_image(ref_img)
    if ref_emb is None:
        print(f"[ERROR] No face found in photo: {photo_path}")
        print("        Use a bright, front-facing photo with a large face.")
        return 2
    print(f"Reference photo: {photo_path}  (detect score {ref_face.score:.2f})")

    gallery = Gallery(threshold=args.threshold)
    gallery.add("reference", ref_emb)
    matcher = VideoMatcher(engine, gallery, threshold=args.threshold)

    source, backend = parse_source(args.camera)
    cap = cv2.VideoCapture(source, backend)
    if not cap.isOpened():
        print(f"[ERROR] Cannot open camera/video: {args.camera}")
        print("        Try another camera with --camera 1")
        return 1

    raw_scores: list[float] = []
    status_counts = {"match": 0, "no_match": 0, "collecting": 0, "no_face": 0}
    verdict = None
    started = time.time()
    window = "webcam_test  (q: quit, r: reset, s: snapshot)"
    width = args.width

    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                break

            frame = cv2.flip(frame, 1)  # mirror

            # raw per-frame similarity (for stats)
            emb, face = engine.embed_image(frame)
            if emb is not None:
                _, raw_score = gallery.match(emb)
                raw_scores.append(raw_score)

            verdict = matcher.push(frame)
            status_counts[verdict.status] = status_counts.get(verdict.status, 0) + 1

            if args.no_window:
                continue

            color = COLORS.get(verdict.status, (200, 200, 200))
            view = frame.copy()

            if face is not None:
                x, y, w, h = face.box
                cv2.rectangle(view, (x, y), (x + w, y + h), color, 2)

            vh, vw = view.shape[:2]
            cv2.rectangle(view, (0, 0), (vw, 74), (28, 28, 32), -1)
            cv2.putText(view, LABELS.get(verdict.status, verdict.status), (16, 32),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, color, 2, cv2.LINE_AA)
            cv2.putText(view, f"score {verdict.score:.3f}   frames {verdict.samples}   threshold {args.threshold:.2f}",
                        (16, 62), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (200, 200, 200), 1, cv2.LINE_AA)

            # score bar + threshold mark
            bar_w = int(max(0.0, min(1.0, verdict.score)) * (vw - 32))
            cv2.rectangle(view, (16, 80), (16 + bar_w, 88), color, -1)
            mark_x = 16 + int(args.threshold * (vw - 32))
            cv2.line(view, (mark_x, 76), (mark_x, 92), (255, 255, 255), 1)

            if width and vw != width:
                view = cv2.resize(view, (width, int(vh * width / vw)))
            cv2.imshow(window, view)

            key = cv2.waitKey(1) & 0xFF
            if key in (27, ord("q")):
                break
            if key == ord("r"):
                matcher.reset()
                raw_scores.clear()
                status_counts = {k: 0 for k in status_counts}
                started = time.time()
                print("Reset")
            if key == ord("s"):
                OUT_DIR.mkdir(exist_ok=True)
                out = OUT_DIR / f"snapshot_{time.strftime('%Y%m%d_%H%M%S')}.jpg"
                cv2.imwrite(str(out), frame)
                print(f"Saved: {out}")
    finally:
        cap.release()
        if not args.no_window:
            cv2.destroyAllWindows()

    elapsed = time.time() - started
    total = sum(status_counts.values())
    print("\n===== RESULT =====")
    if total == 0:
        print("No frames processed.")
        return 1

    print(f"Frames: {total}  ({elapsed:.1f}s, {total / max(elapsed, 1e-6):.1f} fps)")
    print(f"Frames with face: {len(raw_scores)} ({len(raw_scores) / total * 100:.0f}%)")
    if raw_scores:
        arr = np.array(raw_scores, dtype=np.float32)
        passed = float((arr >= args.threshold).mean() * 100)
        print(f"Similarity  avg {arr.mean():.3f} / median {np.median(arr):.3f} / max {arr.max():.3f} / min {arr.min():.3f}")
        print(f"Frames over threshold ({args.threshold:.2f}): {passed:.0f}%")
    print(f"Status counts: match {status_counts['match']} / no_match {status_counts['no_match']} / "
          f"collecting {status_counts['collecting']} / no_face {status_counts['no_face']}")
    if verdict is not None:
        final = "SAME PERSON" if verdict.status == "match" else ("NOT THE SAME" if verdict.status == "no_match" else verdict.status.upper())
        print(f"FINAL: {final}  (score {verdict.score:.3f})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
