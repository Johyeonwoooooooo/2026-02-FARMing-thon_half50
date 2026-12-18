"""얼굴 동일인 판정 웹 서버 (Flask).

실행:
    python develop/faceid/app/server.py
    → 브라우저에서 http://localhost:8000 접속

API:
    POST /api/enroll   {"person_id": "kim", "images": ["data:image/jpeg;base64,..."]}
    POST /api/verify   {"image": "data:image/jpeg;base64,..."}   ← 0.2초마다 호출
    POST /api/reset    판정 기록 초기화
    GET  /api/people   등록된 사람 목록
"""

from __future__ import annotations

import base64
import os
import sys
import threading
from pathlib import Path

from flask import Flask, jsonify, render_template, request

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from faceid import FaceEngine, Gallery, VideoMatcher, decode_image  # noqa: E402
from faceid.core import SIM_THRESHOLD  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DB = Path(os.environ.get("FACEID_DB", ROOT / "db" / "gallery.json"))
THRESHOLD = float(os.environ.get("FACEID_THRESHOLD", SIM_THRESHOLD))

app = Flask(__name__, template_folder="templates")

engine = FaceEngine()
gallery = Gallery.load(DB)
gallery.threshold = THRESHOLD
matcher = VideoMatcher(engine, gallery, threshold=THRESHOLD)

# OpenCV 객체는 스레드 안전하지 않으므로 모든 처리를 직렬화한다
_lock = threading.Lock()


def _to_image(data_url: str):
    if not isinstance(data_url, str) or not data_url:
        raise ValueError("이미지 데이터가 없습니다")
    if "," in data_url and data_url.startswith("data:"):
        data_url = data_url.split(",", 1)[1]
    return decode_image(base64.b64decode(data_url))


@app.get("/")
def index():
    return render_template("index.html", threshold=THRESHOLD, people=list(gallery.people))


@app.get("/api/people")
def people():
    with _lock:
        return jsonify({
            "people": [{"id": pid, "photos": len(e)} for pid, e in gallery.people.items()],
            "threshold": gallery.threshold,
        })


@app.post("/api/enroll")
def enroll():
    body = request.get_json(silent=True) or {}
    person_id = (body.get("person_id") or "").strip()
    images = body.get("images") or ([body["image"]] if body.get("image") else [])

    if not person_id:
        return jsonify({"ok": False, "error": "person_id 가 필요합니다"}), 400
    if not images:
        return jsonify({"ok": False, "error": "images 가 필요합니다"}), 400

    added, skipped = 0, []
    with _lock:
        for i, data in enumerate(images):
            try:
                img = _to_image(data)
                emb, face = engine.embed_image(img)
            except Exception as e:  # noqa: BLE001
                skipped.append(f"{i + 1}번째: {e}")
                continue
            if emb is None:
                skipped.append(f"{i + 1}번째: 얼굴 없음")
                continue
            gallery.add(person_id, emb)
            added += 1
        if added:
            gallery.save(DB)
            matcher.reset()

    if added == 0:
        return jsonify({"ok": False, "error": "등록된 사진이 없습니다", "details": skipped}), 400
    return jsonify({"ok": True, "person_id": person_id, "added": added, "skipped": skipped})


@app.post("/api/verify")
def verify():
    body = request.get_json(silent=True) or {}
    try:
        img = _to_image(body.get("image", ""))
    except Exception as e:  # noqa: BLE001
        return jsonify({"ok": False, "error": str(e)}), 400

    with _lock:
        verdict = matcher.push(img)
    return jsonify({"ok": True, **verdict.to_dict(), "threshold": gallery.threshold})


@app.post("/api/reset")
def reset():
    with _lock:
        matcher.reset()
    return jsonify({"ok": True})


@app.delete("/api/people/<person_id>")
def delete_person(person_id: str):
    with _lock:
        if gallery.people.pop(person_id, None) is None:
            return jsonify({"ok": False, "error": "없는 사람입니다"}), 404
        gallery.save(DB)
        matcher.reset()
    return jsonify({"ok": True})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    print(f"등록된 사람: {list(gallery.people) or '없음'}")
    print(f"http://localhost:{port} 에서 열어보세요")
    app.run(host="127.0.0.1", port=port, debug=False, threaded=True)
