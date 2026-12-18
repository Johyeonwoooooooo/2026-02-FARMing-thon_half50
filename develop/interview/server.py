"""Local interview console with in-memory dialogue sessions; no files or database."""

import io
import os
import struct
import threading
import wave
from pathlib import Path

from dotenv import dotenv_values
from flask import Flask, abort, jsonify, render_template, request, send_from_directory

from .assets import assetsDir, hashes
from .conversation_analysis import runConversationAnalysis
from .conversation_store import ConversationStore, SessionInputError, SessionNotFound
from .knowledge import (
    KnowledgeError,
    benefits,
    questions,
    resolveBenefit,
    sanitizeSnapshot,
)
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
    if request.method in ("POST", "PATCH"):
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


_selectionLock = threading.Lock()
_selection = {"benefit": None, "snapshot": None}
conversationStore = ConversationStore()


def sessionSummary(benefit, snapshot):
    info = benefits[benefit]
    return {
        "selected": True,
        "benefit": benefit,
        "benefitId": info["benefitId"],
        "ontologyForm": info["benefitId"],
        "hasSnapshot": snapshot is not None,
        "snapshot": None if snapshot is None else {
            "source": snapshot.get("source"),
            "serviceId": snapshot.get("serviceId"),
            "title": snapshot.get("title"),
            "fetchedAt": snapshot.get("fetchedAt"),
            "snapshotVersion": snapshot.get("snapshotVersion"),
        },
    }


@app.get("/")
def index():
    with _selectionLock:
        selectedBenefit = _selection["benefit"]
    requested = resolveBenefit(request.args.get("benefit"))
    selectedBenefit = requested or selectedBenefit or next(iter(benefits))
    return render_template(
        "index.html", benefits=benefits, questions=questions,
        selectedBenefit=selectedBenefit,
        ready=bool(app.config["API_KEY"]), llm=app.config["LLM_MODEL"], stt=app.config["STT_MODEL"],
    )


@app.get("/api/session")
def getSession():
    with _selectionLock:
        benefit, snapshot = _selection["benefit"], _selection["snapshot"]
    if not benefit:
        return jsonify({"selected": False})
    return jsonify(sessionSummary(benefit, snapshot))


@app.post("/api/session")
def selectSession():
    """Selection -> interview handoff: store one form and an optional snapshot."""
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return jsonify(error="선택한 서비스를 확인해 주세요."), 400
    benefit = resolveBenefit(body.get("benefit", ""))
    if not benefit:
        return jsonify(error="지원하지 않는 서비스입니다."), 400
    snapshot = body.get("snapshot")
    try:
        cleanSnapshot = (
            sanitizeSnapshot(snapshot, benefits[benefit]["benefitId"])
            if snapshot is not None else None
        )
    except KnowledgeError:
        return jsonify(error="선택한 서비스와 정책 스냅샷이 일치하지 않거나 형식이 올바르지 않습니다."), 400
    with _selectionLock:
        _selection["benefit"] = benefit
        _selection["snapshot"] = cleanSnapshot
    return jsonify({"ok": True, **sessionSummary(benefit, cleanSnapshot)})


@app.delete("/api/session")
def clearSession():
    with _selectionLock:
        _selection["benefit"] = None
        _selection["snapshot"] = None
    return jsonify({"ok": True})


@app.post("/api/interview/sessions")
def createConversationSession():
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return jsonify(error="선택한 복지 서식을 확인해 주세요."), 400
    try:
        summary = conversationStore.create(body.get("benefit"), body.get("snapshot"))
    except SessionInputError as exc:
        message = (
            "지원하지 않는 복지 서식입니다." if exc.code == "unsupportedBenefit"
            else "선택한 서식과 정책 스냅샷이 일치하지 않거나 형식이 올바르지 않습니다."
        )
        return jsonify(error=message, code=exc.code), 400
    except KnowledgeError:
        return jsonify(error="복지 안내 근거를 확인할 수 없습니다. 자료를 점검한 후 다시 시도해 주세요."), 503
    return jsonify({"ok": True, **summary})


@app.post("/api/interview/sessions/<sessionId>/turns")
def addConversationTurn(sessionId):
    body = request.get_json(silent=True)
    try:
        turn = conversationStore.addTurn(sessionId, body)
    except SessionNotFound:
        return jsonify(error="대화 세션을 찾을 수 없습니다. 새 상담을 시작해 주세요."), 404
    except SessionInputError as exc:
        if exc.code == "turnLimit":
            return jsonify(error="대화 기록이 너무 많습니다. 새 상담을 시작해 주세요.", code=exc.code), 409
        return jsonify(error="화자와 발화 내용을 확인해 주세요.", code=exc.code), 400
    with conversationStore.locked(sessionId) as session:
        turnCount = len(session.turns)
        sessionRevision = session.revision
    return jsonify({
        "ok": True,
        "turn": turn,
        "turnCount": turnCount,
        "sessionRevision": sessionRevision,
    })


@app.patch("/api/interview/sessions/<sessionId>/turns/<turnId>")
def updateConversationTurn(sessionId, turnId):
    body = request.get_json(silent=True)
    try:
        turn = conversationStore.updateTurn(sessionId, turnId, body)
    except SessionNotFound:
        return jsonify(error="수정할 발화 또는 대화 세션을 찾을 수 없습니다."), 404
    except SessionInputError as exc:
        return jsonify(error="화자와 발화 내용을 확인해 주세요.", code=exc.code), 400
    with conversationStore.locked(sessionId) as session:
        turnCount = len(session.turns)
        sessionRevision = session.revision
    return jsonify({
        "ok": True,
        "turn": turn,
        "turnCount": turnCount,
        "sessionRevision": sessionRevision,
    })


@app.post("/api/interview/sessions/<sessionId>/analyze")
def analyzeConversationSession(sessionId):
    try:
        with conversationStore.locked(sessionId) as session:
            state = conversationStore.stateOf(session)
            result, updates = runConversationAnalysis(
                state, app.config["API_KEY"], app.config["LLM_MODEL"],
            )
            if updates:
                conversationStore.applyUpdates(session, updates)
    except SessionNotFound:
        return jsonify(error="대화 세션을 찾을 수 없습니다. 새 상담을 시작해 주세요."), 404
    except KnowledgeError:
        return jsonify(error="복지 안내 근거를 확인할 수 없습니다. 자료를 점검한 후 다시 시도해 주세요."), 503
    status = 200 if result.get("analysisAvailable") else 503
    return jsonify(result), status


@app.delete("/api/interview/sessions/<sessionId>")
def deleteConversationSession(sessionId):
    conversationStore.delete(sessionId)
    return jsonify({"ok": True})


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
    step = body.get("step", "")
    benefitRaw = body.get("benefit", "")
    text = body.get("text", "")
    name = body.get("name", "")
    if (
        not all(isinstance(v, str) for v in (step, benefitRaw, text, name))
        or step not in questions or not 0 < len(text.strip()) <= 600
    ):
        return jsonify(error="질문과 답변을 확인해 주세요."), 400
    if benefitRaw.strip():
        benefit = resolveBenefit(benefitRaw)
    else:
        with _selectionLock:
            benefit = _selection["benefit"]
    if not benefit:
        return jsonify(error="질문과 답변을 확인해 주세요."), 400
    with _selectionLock:
        snapshot = (
            _selection["snapshot"]
            if _selection["benefit"] == benefit else None
        )
    if step == "name":
        if not 1 <= len(name.strip()) <= 40:
            return jsonify(error="대조할 성명을 입력해 주세요."), 400
        return jsonify(reviewName(name.strip(), text.strip()))
    return jsonify(reviewAnswer(
        app.config["API_KEY"], app.config["LLM_MODEL"], step, benefit, text.strip(),
        snapshot if step in ("benefit", "understanding") else None,
    ))
