"""Local interview console. No session, files, or database for interview data."""

import io
import os
import struct
import wave
from pathlib import Path

from dotenv import dotenv_values
from flask import Flask, abort, jsonify, render_template, request, send_from_directory

from .assets import assetsDir, hashes
from .knowledge import KnowledgeError, benefits, questions
from .provider import ProviderError, transcribe
from .review import reviewAnswer, reviewName

repoRoot = Path(__file__).resolve().parents[2]
settings = {**dotenv_values(repoRoot / ".env", encoding="utf-8-sig"), **os.environ}
app = Flask(__name__)
app.config.update(
    MAX_CONTENT_LENGTH=1_100_000,
    TRUSTED_HOSTS=["127.0.0.1", "localhost"],
    API_KEY=(settings.get("API_KEY") or settings.get("OPENROUTER_API_KEY") or "").strip(),
    LLM_MODEL=settings.get("LLM_MODEL") or "openai/gpt-4.1-mini",
    STT_MODEL=settings.get("STT_MODEL") or "openai/gpt-4o-mini-transcribe",
)


@app.before_request
def requireLocalConsole():
    if request.method == "POST":
        if request.headers.get("X-Interview") != "1" or request.headers.get("Origin") not in (
            None, request.host_url.rstrip("/")
        ):
            abort(403)


@app.after_request
def protect(response):
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-Content-Type-Options"] = "nosniff"
    if request.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.errorhandler(ProviderError)
def providerError(error):
    return jsonify(error=str(error)), 502


@app.errorhandler(KnowledgeError)
def knowledgeError(_error):
    return jsonify(error="복지 안내 근거를 확인할 수 없습니다. 자료를 점검한 후 다시 시도해 주세요."), 503


@app.errorhandler(413)
def tooLarge(_error):
    return jsonify(error="30초 이내로 답변해 주세요."), 413


@app.get("/")
def index():
    return render_template(
        "index.html", benefits=benefits, questions=questions,
        ready=bool(app.config["API_KEY"]), llm=app.config["LLM_MODEL"], stt=app.config["STT_MODEL"],
    )


@app.get("/vision/<path:name>")
def asset(name):
    if name not in hashes or not app.config.get("VISION_READY"):
        abort(404)
    mime = "application/wasm" if name.endswith(".wasm") else (
        "application/octet-stream" if name.endswith(".task") else "text/javascript"
    )
    return send_from_directory(assetsDir, name, mimetype=mime)


@app.post("/api/transcribe")
def speech():
    if request.mimetype != "audio/wav":
        return jsonify(error="WAV 음성이 필요합니다."), 400
    content = request.get_data()
    try:
        with wave.open(io.BytesIO(content), "rb") as audio:
            frames = audio.getnframes()
            if (audio.getnchannels(), audio.getsampwidth(), audio.getframerate()) != (1, 2, 16000):
                raise ValueError
            if not 4000 <= frames <= 480000 or len(audio.readframes(frames)) != frames * 2:
                raise ValueError
    except (EOFError, ValueError, wave.Error, struct.error):
        return jsonify(error="16 kHz 모노 WAV로 0.25~30초 녹음해 주세요."), 400
    return jsonify(text=transcribe(app.config["API_KEY"], app.config["STT_MODEL"], content))


@app.post("/api/review")
def review():
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return jsonify(error="질문과 답변을 확인해 주세요."), 400
    step, benefit, text, name = (body.get(k, "") for k in ("step", "benefit", "text", "name"))
    if (
        not all(isinstance(v, str) for v in (step, benefit, text, name))
        or step not in questions or benefit not in benefits or not 0 < len(text.strip()) <= 600
    ):
        return jsonify(error="질문과 답변을 확인해 주세요."), 400
    if step == "name":
        if not 1 <= len(name.strip()) <= 40:
            return jsonify(error="대조할 성명을 입력해 주세요."), 400
        return jsonify(reviewName(name.strip(), text.strip()))
    return jsonify(reviewAnswer(
        app.config["API_KEY"], app.config["LLM_MODEL"], step, benefit, text.strip()
    ))
