"""Experiment F: local webcam verification tool (separate from the service app).

Run:
    python develop/faceid/benchmark/webcam_test.py
    -> open http://localhost:8010   (needs a real webcam in the browser)

What it does
  - Register participants (anonymous IDs like B001, up to 3 webcam photos each)
  - Verify a live webcam session (multi-frame logic from faceid/video.py) against
    the selected participant (genuine) AND against every other participant
    (impostor trials), each with its OWN independent frame buffer
  - Per-frame quality gate (too small / too dark / too bright / blurry) is separated
    from no-face frames, collecting, abstain, admin-review, match and no-match
  - Compare current threshold (0.40) vs recommended threshold (calibration result)
  - Log session-level outcomes to CSV, download CSV, delete all test data
  - Raw video/images are never stored; only 128-dim embeddings and session scores.
    Registration and session start require explicit consent.

Session status model (also written to CSV `outcome`)
  genuine  : match | no_match | admin_review | abstain | quality_insufficient | no_face
  impostor : false_accept | rejected | admin_review | abstain | quality_insufficient | no_face
    - no_face             : zero usable frames because no face was detected
    - quality_insufficient: zero usable frames because every detected face failed the quality gate
    - abstain             : fewer than MIN_SAMPLES valid frames (judgment deferred)
    - admin_review        : current/recommended threshold decisions disagree
    - match/no_match/rejected/false_accept use the current threshold rule
      (>= MIN_SAMPLES valid frames and >= 70% of them >= threshold)

APIs used by the page (also usable headless):
  POST   /api/register          {label, images:[dataURL,...], consent:true}
  GET    /api/state
  POST   /api/session/start     {participant_id, condition, consent:true}
  POST   /api/session/frame     {session_id, image}
  POST   /api/session/finish    {session_id}
  GET    /api/results
  GET    /api/results.csv
  GET    /api/stats
  DELETE /api/data
"""

from __future__ import annotations

import base64
import csv
import json
import os
import sys
import threading
import time
import uuid
from collections import deque
from pathlib import Path

import cv2
import numpy as np
from flask import Flask, Response, jsonify, render_template, request

BENCH = Path(__file__).resolve().parent
sys.path.insert(0, str(BENCH))
sys.path.insert(0, str(BENCH.parent))

from paths import CURRENT_THRESHOLD, RESULTS_DIR  # noqa: E402
from faceid import FaceEngine, decode_image  # noqa: E402

WEB_DIR = BENCH / "webcam_data"
PARTICIPANTS_JSON = WEB_DIR / "participants.json"
RESULTS_CSV = WEB_DIR / "results.csv"

WINDOW = 15
MIN_SAMPLES = 8
RATIO = 0.7

# quality gate on 320x240 webcam frames (detected face already passed YuNet score>=0.80)
MIN_FACE_WIDTH_RATIO = 0.08     # face box width / frame width
MIN_BRIGHTNESS = 35.0
MAX_BRIGHTNESS = 225.0
MIN_SHARPNESS = 25.0            # variance of Laplacian on face crop

CONDITIONS = [
    ("normal", "일반 조명"),
    ("dim_light", "어두운 환경"),
    ("glasses", "안경 착용"),
    ("side_face", "측면 얼굴"),
    ("far_distance", "카메라 거리 변화"),
    ("sitting", "앉은 자세"),
    ("lying_down", "누운 자세"),
]

CSV_FIELDS = [
    "timestamp", "session_id", "probe_label", "condition", "task", "target_id", "target_label",
    "frames", "face_frames", "quality_fail_frames", "no_face_frames",
    "score", "matched_current", "matched_recommended", "outcome",
]

SPECIAL_STATUSES = ("no_face", "quality_insufficient", "abstain", "admin_review")


def load_recommended_threshold() -> float:
    p = RESULTS_DIR / "summary_thresholds.json"
    if p.exists():
        try:
            st = json.loads(p.read_text(encoding="utf-8"))
            t = st.get("calibration", {}).get("t_fmr_0.01pct")
            if t is not None:
                return float(t)
        except Exception:  # noqa: BLE001
            pass
    return CURRENT_THRESHOLD


app = Flask(__name__, template_folder="templates")
engine = FaceEngine()
lock = threading.Lock()
RECOMMENDED = load_recommended_threshold()

participants: list[dict] = []
if PARTICIPANTS_JSON.exists():
    try:
        participants = json.loads(PARTICIPANTS_JSON.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        participants = []

sessions: dict[str, dict] = {}


# ------------------------------------------------------------------ helpers
def save_participants() -> None:
    WEB_DIR.mkdir(parents=True, exist_ok=True)
    PARTICIPANTS_JSON.write_text(json.dumps(participants, ensure_ascii=False, indent=2), encoding="utf-8")


def to_image(data_url: str) -> np.ndarray:
    if "," in data_url and data_url.startswith("data:"):
        data_url = data_url.split(",", 1)[1]
    return decode_image(base64.b64decode(data_url))


def norm_embedding(e: np.ndarray) -> np.ndarray:
    e = np.asarray(e, dtype=np.float32).ravel()
    return e / max(float(np.linalg.norm(e)), 1e-12)


def quality_check(img: np.ndarray, face) -> tuple[bool, str]:
    """Return (ok, reason). Uses the detected face box + frame pixels only (no storage)."""
    h, w = img.shape[:2]
    x, y, bw, bh = face.box
    if bw <= 0 or bh <= 0:
        return False, "invalid_box"
    if bw / max(w, 1) < MIN_FACE_WIDTH_RATIO:
        return False, "face_too_small"
    x0, y0 = max(0, int(x)), max(0, int(y))
    x1, y1 = min(w, int(x + bw)), min(h, int(y + bh))
    crop = img[y0:y1, x0:x1]
    if crop.size == 0:
        return False, "invalid_box"
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    bright = float(gray.mean())
    if bright < MIN_BRIGHTNESS:
        return False, "too_dark"
    if bright > MAX_BRIGHTNESS:
        return False, "too_bright"
    sharp = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    if sharp < MIN_SHARPNESS:
        return False, "too_blurry"
    return True, "ok"


def buffer_stats(buf: deque, t: float) -> dict:
    """Threshold stats for one identity's independent buffer."""
    n = len(buf)
    if n == 0:
        return {"matched": False, "score": 0.0, "samples": 0, "pass_ratio": 0.0, "scores": []}
    arr = np.asarray(buf, dtype=np.float32)
    ratio = float((arr >= t).mean())
    median = float(np.median(arr))
    matched = n >= MIN_SAMPLES and ratio >= RATIO
    score = float(np.median(arr[arr >= t])) if matched else median
    return {"matched": bool(matched), "score": score, "samples": n,
            "pass_ratio": ratio, "scores": arr.tolist()}


def judge_target(buf: deque, t_cur: float, t_rec: float, valid_frames: int,
                 quality_fail_frames: int, no_face_frames: int) -> dict:
    """Final status for one target in a finished session."""
    n = len(buf)
    if n == 0:
        if valid_frames == 0 and quality_fail_frames > 0:
            status = "quality_insufficient"
        elif valid_frames == 0 and no_face_frames > 0:
            status = "no_face"
        else:
            status = "no_face" if no_face_frames >= quality_fail_frames else "quality_insufficient"
        return {"status": status, "matched": False, "matched_recommended": False,
                "score": 0.0, "score_recommended": 0.0, "pass_ratio": 0.0, "samples": n}
    cur = buffer_stats(buf, t_cur)
    rec = buffer_stats(buf, t_rec)
    if n < MIN_SAMPLES:
        status = "abstain"
    elif cur["matched"] != rec["matched"]:
        status = "admin_review"
    elif cur["matched"]:
        status = "match"
    else:
        status = "no_match"
    return {"status": status, "matched": cur["matched"], "matched_recommended": rec["matched"],
            "score": cur["score"], "score_recommended": rec["score"],
            "pass_ratio": cur["pass_ratio"], "samples": n}


def live_status(state: dict, buf: deque, t: float) -> dict:
    n = len(buf)
    if n == 0:
        if state["face_frames"] == 0 and state["quality_fail_frames"] > 0 and state["no_face_frames"] == 0:
            status = "quality_insufficient"
        elif state["face_frames"] == 0:
            status = "no_face"
        else:
            status = "collecting"
        return {"status": status, "score": 0.0, "samples": 0}
    st = buffer_stats(buf, t)
    if n < MIN_SAMPLES:
        return {"status": "collecting", "score": round(st["score"], 4), "samples": n}
    return {"status": "match" if st["matched"] else "no_match",
            "score": round(st["score"], 4), "samples": n}


def read_results() -> list[dict]:
    if not RESULTS_CSV.exists():
        return []
    with open(RESULTS_CSV, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def append_results(rows: list[dict]) -> None:
    WEB_DIR.mkdir(parents=True, exist_ok=True)
    new = not RESULTS_CSV.exists()
    with open(RESULTS_CSV, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        if new:
            w.writeheader()
        for r in rows:
            w.writerow(r)


def get_participant(pid: str) -> dict | None:
    for p in participants:
        if p["id"] == pid:
            return p
    return None


def is_consented(body: dict) -> bool:
    return body.get("consent") is True


# ------------------------------------------------------------------ routes
@app.get("/")
def index():
    return render_template(
        "webcam_bench.html",
        threshold_current=CURRENT_THRESHOLD,
        threshold_recommended=RECOMMENDED,
        conditions=CONDITIONS,
    )


@app.get("/api/state")
def api_state():
    return jsonify({
        "participants": [{"id": p["id"], "label": p["label"], "templates": len(p["templates"])}
                         for p in participants],
        "threshold_current": CURRENT_THRESHOLD,
        "threshold_recommended": RECOMMENDED,
        "conditions": CONDITIONS,
        "n_results": len(read_results()),
    })


@app.post("/api/register")
def api_register():
    body = request.get_json(silent=True) or {}
    if not is_consented(body):
        return jsonify({"ok": False, "error": "consent required"}), 400
    label = (body.get("label") or "").strip() or "anonymous"
    images = body.get("images") or []
    if not images:
        return jsonify({"ok": False, "error": "images required"}), 400
    if len(images) > 3:
        images = images[:3]
    if len(participants) >= 200:
        return jsonify({"ok": False, "error": "too many participants"}), 400

    embeds, skipped = [], []
    with lock:
        for i, d in enumerate(images):
            try:
                img = to_image(d)
                faces = engine.detect(img)
                if not faces:
                    skipped.append(f"{i + 1}: no face")
                    continue
                face = faces[0]
                ok, reason = quality_check(img, face)
                if not ok:
                    skipped.append(f"{i + 1}: {reason}")
                    continue
                emb = engine.embed(img, face)
            except Exception as e:  # noqa: BLE001
                skipped.append(f"{i + 1}: {e}")
                continue
            embeds.append([round(float(x), 6) for x in norm_embedding(emb)])
        if not embeds:
            return jsonify({"ok": False, "error": "no usable face", "skipped": skipped}), 400
        pid = f"B{len(participants) + 1:03d}"
        participants.append({
            "id": pid, "label": label, "templates": embeds,
            "templates_count": len(embeds), "consent": True,
            "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        })
        save_participants()
    return jsonify({"ok": True, "id": pid, "templates": len(embeds), "skipped": skipped})


@app.post("/api/session/start")
def api_start():
    body = request.get_json(silent=True) or {}
    if not is_consented(body):
        return jsonify({"ok": False, "error": "consent required"}), 400
    pid = body.get("participant_id")
    condition = body.get("condition") or "normal"
    if get_participant(pid) is None:
        return jsonify({"ok": False, "error": "unknown participant_id"}), 400
    if len(participants) < 1:
        return jsonify({"ok": False, "error": "no participants"}), 400
    sid = uuid.uuid4().hex[:12]
    with lock:
        sessions[sid] = {
            "id": sid, "probe_pid": pid, "condition": condition,
            "targets": [p["id"] for p in participants],
            "buffers": {p["id"]: deque(maxlen=WINDOW) for p in participants},
            "frames": 0, "face_frames": 0, "miss": 0,
            "quality_fail_frames": 0, "no_face_frames": 0,
            "started": time.time(),
        }
    return jsonify({"ok": True, "session_id": sid, "targets": [p["id"] for p in participants],
                    "threshold_current": CURRENT_THRESHOLD, "threshold_recommended": RECOMMENDED})


@app.post("/api/session/frame")
def api_frame():
    body = request.get_json(silent=True) or {}
    sid = body.get("session_id")
    s = sessions.get(sid)
    if s is None:
        return jsonify({"ok": False, "error": "unknown session_id"}), 404
    try:
        img = to_image(body.get("image", ""))
    except Exception as e:  # noqa: BLE001
        return jsonify({"ok": False, "error": str(e)}), 400

    with lock:
        s["frames"] += 1
        faces = engine.detect(img)
        no_face = False
        quality_fail = False
        quality_reason = None
        if not faces:
            s["no_face_frames"] += 1
            s["miss"] += 1
            no_face = True
            if s["miss"] >= 3:
                for b in s["buffers"].values():
                    b.clear()
        else:
            s["miss"] = 0
            face = faces[0]
            ok, quality_reason = quality_check(img, face)
            if not ok:
                s["quality_fail_frames"] += 1
                quality_fail = True
            else:
                emb = engine.embed(img, face)
                s["face_frames"] += 1
                en = norm_embedding(emb)
                for pid in s["targets"]:
                    t = get_participant(pid)
                    T = np.asarray(t["templates"], dtype=np.float32)
                    score = float(np.max(T @ en))
                    s["buffers"][pid].append(score)

        probe = s["probe_pid"]
        live_cur = live_status(s, s["buffers"][probe], CURRENT_THRESHOLD)
        live_rec = live_status(s, s["buffers"][probe], RECOMMENDED)
        others = []
        for pid in s["targets"]:
            if pid == probe:
                continue
            j = live_status(s, s["buffers"][pid], CURRENT_THRESHOLD)
            others.append({"id": pid, "label": get_participant(pid)["label"], "score": j["score"],
                           "status": j["status"]})
        others.sort(key=lambda x: -x["score"])
        return jsonify({
            "ok": True, "frames": s["frames"], "face_frames": s["face_frames"],
            "no_face": no_face, "quality_fail": quality_fail, "quality_reason": quality_reason,
            "quality_fail_frames": s["quality_fail_frames"], "no_face_frames": s["no_face_frames"],
            "live": live_cur, "live_recommended": live_rec,
            "top_other": others[0] if others else None,
        })


@app.post("/api/session/finish")
def api_finish():
    body = request.get_json(silent=True) or {}
    sid = body.get("session_id")
    s = sessions.get(sid)
    if s is None:
        return jsonify({"ok": False, "error": "unknown session_id"}), 404

    with lock:
        probe = s["probe_pid"]
        probe_p = get_participant(probe)
        now = time.strftime("%Y-%m-%d %H:%M:%S")
        rows = []
        genuine = None
        impostor_decisions = []
        for pid in s["targets"]:
            p = get_participant(pid)
            j = judge_target(s["buffers"][pid], CURRENT_THRESHOLD, RECOMMENDED,
                             s["face_frames"], s["quality_fail_frames"], s["no_face_frames"])
            is_genuine = pid == probe
            if is_genuine:
                outcome = j["status"]
                genuine = {"target_id": pid, "target_label": p["label"], "status": j["status"],
                           "matched_current": j["matched"], "matched_recommended": j["matched_recommended"],
                           "score": round(j["score"], 4), "score_recommended": round(j["score_recommended"], 4),
                           "pass_ratio_current": round(j["pass_ratio"], 3), "samples": j["samples"]}
            else:
                if j["status"] in SPECIAL_STATUSES:
                    outcome = j["status"]
                else:
                    outcome = "false_accept" if j["matched"] else "rejected"
                impostor_decisions.append({"target_id": pid, "target_label": p["label"],
                                           "matched_current": j["matched"],
                                           "matched_recommended": j["matched_recommended"],
                                           "score": round(j["score"], 4), "outcome": outcome})
            rows.append({
                "timestamp": now, "session_id": sid, "probe_label": probe_p["label"],
                "condition": s["condition"], "task": "genuine" if is_genuine else "impostor",
                "target_id": pid, "target_label": p["label"],
                "frames": s["frames"], "face_frames": s["face_frames"],
                "quality_fail_frames": s["quality_fail_frames"], "no_face_frames": s["no_face_frames"],
                "score": f"{j['score']:.4f}", "matched_current": int(j["matched"]),
                "matched_recommended": int(j["matched_recommended"]), "outcome": outcome,
            })
        append_results(rows)
        sessions.pop(sid, None)

    return jsonify({
        "ok": True, "genuine": genuine,
        "impostor_trials": len(impostor_decisions),
        "false_accepts_current": sum(1 for x in impostor_decisions if x["outcome"] == "false_accept"),
        "false_accepts_recommended": sum(1 for x in impostor_decisions
                                         if x["matched_recommended"] and x["outcome"] not in SPECIAL_STATUSES),
        "special_statuses": [x for x in impostor_decisions if x["outcome"] in SPECIAL_STATUSES],
        "top_impostor": max(impostor_decisions, key=lambda x: x["score"]) if impostor_decisions else None,
        "thresholds": {"current": CURRENT_THRESHOLD, "recommended": RECOMMENDED},
        "impostors": impostor_decisions,
        "frames": s["frames"], "face_frames": s["face_frames"],
        "quality_fail_frames": s["quality_fail_frames"], "no_face_frames": s["no_face_frames"],
    })


@app.get("/api/results")
def api_results():
    limit = int(request.args.get("limit", 200))
    all_rows = read_results()
    return jsonify({"rows": all_rows[-limit:], "total": len(all_rows)})


@app.get("/api/results.csv")
def api_results_csv():
    if not RESULTS_CSV.exists():
        return Response("no results yet\n", mimetype="text/plain")
    return Response(RESULTS_CSV.read_bytes(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=webcam_benchmark_results.csv"})


@app.get("/api/stats")
def api_stats():
    rows = read_results()
    gen = [r for r in rows if r["task"] == "genuine"]
    imp = [r for r in rows if r["task"] == "impostor"]

    def rate(a, b):
        return (a / b) if b else None

    g_status = {k: sum(1 for r in gen if r["outcome"] == k)
                for k in ["match", "no_match", "admin_review", "abstain", "quality_insufficient", "no_face"]}
    i_status = {k: sum(1 for r in imp if r["outcome"] == k)
                for k in ["false_accept", "rejected", "admin_review", "abstain",
                          "quality_insufficient", "no_face"]}
    # raw threshold-rule counts and decided-session rates (special states are excluded from decided)
    g_cur_decided = sum(1 for r in gen if r["outcome"] in ("match", "no_match") and r["matched_current"] == "1")
    g_rec_decided = sum(1 for r in gen if r["outcome"] in ("match", "no_match") and r["matched_recommended"] == "1")
    i_cur_fa = sum(1 for r in imp if r["outcome"] in ("false_accept", "rejected") and r["matched_current"] == "1")
    i_rec_fa = sum(1 for r in imp if r["outcome"] in ("false_accept", "rejected") and r["matched_recommended"] == "1")
    g_decided = g_status["match"] + g_status["no_match"]
    i_decided = i_status["false_accept"] + i_status["rejected"]
    return jsonify({
        "genuine_sessions": len(gen),
        "impostor_trials": len(imp),
        "genuine_status": g_status,
        "impostor_status": i_status,
        # decided-session rates (exclude abstain/admin_review/quality/no_face)
        "FRR_current_decided": rate(g_decided - g_cur_decided, g_decided),
        "FRR_recommended_decided": rate(g_decided - g_rec_decided, g_decided),
        "FAR_current_decided": rate(i_cur_fa, i_decided),
        "FAR_recommended_decided": rate(i_rec_fa, i_decided),
        # strict rates: non-decisions count against genuine; only decided matches count as false accept
        "FRR_current_all": rate(len(gen) - g_cur_decided, len(gen)),
        "FRR_recommended_all": rate(len(gen) - g_rec_decided, len(gen)),
        "FAR_current_all": rate(i_cur_fa, len(imp)),
        "FAR_recommended_all": rate(i_rec_fa, len(imp)),
        # legacy keys kept for the page (same as decided rates above)
        "FRR_current": rate(g_decided - g_cur_decided, g_decided),
        "FRR_recommended": rate(g_decided - g_rec_decided, g_decided),
        "FAR_current": rate(i_cur_fa, i_decided),
        "FAR_recommended": rate(i_rec_fa, i_decided),
        "false_accepts_current": i_status["false_accept"],
        "false_accepts_recommended": i_rec_fa,
        "by_condition": {c: {
            "genuine": sum(1 for r in gen if r["condition"] == c),
            "genuine_match": sum(1 for r in gen if r["condition"] == c and r["outcome"] == "match"),
            "genuine_special": sum(1 for r in gen if r["condition"] == c and r["outcome"] in SPECIAL_STATUSES),
            "impostor": sum(1 for r in imp if r["condition"] == c),
            "false_accept": sum(1 for r in imp if r["condition"] == c and r["outcome"] == "false_accept"),
            "impostor_special": sum(1 for r in imp if r["condition"] == c and r["outcome"] in SPECIAL_STATUSES),
        } for c, _ in CONDITIONS},
    })


@app.delete("/api/data")
def api_delete():
    with lock:
        participants.clear()
        sessions.clear()
        for p in (PARTICIPANTS_JSON, RESULTS_CSV):
            if p.exists():
                p.unlink()
    return jsonify({"ok": True})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8010))
    WEB_DIR.mkdir(parents=True, exist_ok=True)
    print(f"faceid webcam tool: http://localhost:{port}")
    print(f"thresholds: current={CURRENT_THRESHOLD} recommended={RECOMMENDED}")
    app.run(host="127.0.0.1", port=port, debug=False, threaded=True)
