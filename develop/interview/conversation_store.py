"""In-memory conversation sessions for the actual interview analysis path.

Only the current server process keeps these sessions. They expire, are capped,
and can be deleted by the client; no conversation text is written to disk.
"""

from __future__ import annotations

from contextlib import contextmanager
from copy import deepcopy
from dataclasses import dataclass, field
from datetime import datetime, timezone
import math
import secrets
import threading
import time

from .knowledge import (
    KnowledgeError,
    benefits,
    buildPolicyReferences,
    resolveBenefit,
    sanitizeSnapshot,
)

speakers = ("caregiver", "senior", "unknown")
maxTurns = 40
maxTextLength = 600
sessionTtlSeconds = 2 * 60 * 60
maxSessions = 100


class SessionInputError(Exception):
    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


class SessionNotFound(Exception):
    pass


@dataclass
class ConversationSession:
    sessionId: str
    benefit: str
    benefitId: str
    snapshot: dict | None
    references: dict
    turns: list[dict] = field(default_factory=list)
    createdAt: str = ""
    updatedAt: str = ""
    startedMonotonic: float = 0.0
    persistentRisks: set[str] = field(default_factory=set)
    clarificationAttempts: int = 0
    lastRetryTurnCount: int = 0
    revision: int = 0
    analyzedRevision: int = -1
    lastDecision: str | None = None
    analysisLock: threading.Lock = field(default_factory=threading.Lock)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _optionalTimestamp(value, fieldName: str) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise SessionInputError(f"invalid{fieldName}")
    if value < 0:
        raise SessionInputError(f"invalid{fieldName}")
    return int(round(value))


class ConversationStore:
    def __init__(self, ttlSeconds: int = sessionTtlSeconds, limit: int = maxSessions):
        self.ttlSeconds = ttlSeconds
        self.limit = limit
        self._lock = threading.RLock()
        self._sessions: dict[str, ConversationSession] = {}

    def _cleanup(self) -> None:
        cutoff = time.monotonic() - self.ttlSeconds
        for sessionId in list(self._sessions):
            session = self._sessions[sessionId]
            if session.startedMonotonic < cutoff:
                del self._sessions[sessionId]

    def create(self, rawBenefit, rawSnapshot=None) -> dict:
        benefit = resolveBenefit(rawBenefit)
        if not benefit:
            raise SessionInputError("unsupportedBenefit")
        benefitId = benefits[benefit]["benefitId"]
        cleanSnapshot = None
        if rawSnapshot is not None:
            try:
                cleanSnapshot = sanitizeSnapshot(rawSnapshot, benefitId)
            except KnowledgeError:
                raise SessionInputError("invalidSnapshot") from None
        # KnowledgeError from missing/invalid ontology propagates as HTTP 503.
        references = buildPolicyReferences(benefitId, cleanSnapshot)
        with self._lock:
            self._cleanup()
            if len(self._sessions) >= self.limit:
                oldest = min(self._sessions.values(), key=lambda item: item.startedMonotonic)
                del self._sessions[oldest.sessionId]
            sessionId = secrets.token_urlsafe(18)
            now = _now()
            session = ConversationSession(
                sessionId=sessionId,
                benefit=benefit,
                benefitId=benefitId,
                snapshot=cleanSnapshot,
                references=references,
                createdAt=now,
                updatedAt=now,
                startedMonotonic=time.monotonic(),
            )
            self._sessions[sessionId] = session
        return {
            "sessionId": sessionId,
            "benefit": benefit,
            "benefitId": benefitId,
            "ontologyForm": benefitId,
            "hasSnapshot": cleanSnapshot is not None,
            "referenceCount": len(references["facts"]),
        }

    @contextmanager
    def locked(self, sessionId: str):
        if not isinstance(sessionId, str) or not sessionId:
            raise SessionNotFound()
        with self._lock:
            self._cleanup()
            session = self._sessions.get(sessionId)
        if session is None:
            raise SessionNotFound()
        with session.analysisLock:
            yield session

    def stateOf(self, session: ConversationSession) -> dict:
        return {
            "sessionId": session.sessionId,
            "benefit": session.benefit,
            "benefitId": session.benefitId,
            "snapshot": deepcopy(session.snapshot),
            "references": deepcopy(session.references),
            "turns": deepcopy(session.turns),
            "persistentRisks": sorted(session.persistentRisks),
            "clarificationAttempts": session.clarificationAttempts,
            "lastRetryTurnCount": session.lastRetryTurnCount,
            "revision": session.revision,
            "analyzedRevision": session.analyzedRevision,
            "lastDecision": session.lastDecision,
            "analysisStale": session.analyzedRevision != session.revision,
        }

    def addTurn(self, sessionId: str, body: dict) -> dict:
        if not isinstance(body, dict):
            raise SessionInputError("invalidTurn")
        speaker = body.get("speaker")
        text = body.get("text")
        if speaker not in speakers or not isinstance(text, str):
            raise SessionInputError("invalidTurn")
        text = text.strip()
        if not 0 < len(text) <= maxTextLength:
            raise SessionInputError("invalidTurn")
        startedAtMs = _optionalTimestamp(body.get("startedAtMs"), "StartedAt")
        endedAtMs = _optionalTimestamp(body.get("endedAtMs"), "EndedAt")
        durationMs = None
        if startedAtMs is not None and endedAtMs is not None and endedAtMs >= startedAtMs:
            durationMs = min(endedAtMs - startedAtMs, 300000)
        else:
            endedAtMs = None if endedAtMs is None or startedAtMs is None else endedAtMs

        with self.locked(sessionId) as session:
            if len(session.turns) >= maxTurns:
                raise SessionInputError("turnLimit")
            responseDelayMs = None
            if speaker == "senior" and session.turns:
                previous = session.turns[-1]
                prevEnd = previous.get("endedAtMs")
                if (
                    previous.get("speaker") == "caregiver"
                    and startedAtMs is not None
                    and prevEnd is not None
                    and 0 <= startedAtMs - prevEnd <= 300000
                ):
                    responseDelayMs = startedAtMs - prevEnd
            turn = {
                "turnId": f"turn-{len(session.turns) + 1}",
                "speaker": speaker,
                "text": text,
                "createdAt": _now(),
                "startedAtMs": startedAtMs,
                "endedAtMs": endedAtMs,
                "durationMs": durationMs,
                "responseDelayMs": responseDelayMs,
            }
            session.turns.append(turn)
            session.revision += 1
            session.lastDecision = None
            session.updatedAt = turn["createdAt"]
            return deepcopy(turn)

    def updateTurn(self, sessionId: str, turnId: str, body: dict) -> dict:
        if not isinstance(body, dict):
            raise SessionInputError("invalidTurn")
        with self.locked(sessionId) as session:
            index = next((i for i, turn in enumerate(session.turns) if turn["turnId"] == turnId), None)
            if index is None:
                raise SessionNotFound()
            existing = session.turns[index]
            speaker = body.get("speaker", existing["speaker"])
            rawText = body.get("text", existing["text"])
            if speaker not in speakers or not isinstance(rawText, str):
                raise SessionInputError("invalidTurn")
            text = rawText.strip()
            if not 0 < len(text) <= maxTextLength:
                raise SessionInputError("invalidTurn")
            startedAtMs = _optionalTimestamp(body.get("startedAtMs", existing.get("startedAtMs")), "StartedAt")
            endedAtMs = _optionalTimestamp(body.get("endedAtMs", existing.get("endedAtMs")), "EndedAt")
            durationMs = None
            if startedAtMs is not None and endedAtMs is not None and endedAtMs >= startedAtMs:
                durationMs = min(endedAtMs - startedAtMs, 300000)
            responseDelayMs = existing.get("responseDelayMs")
            if speaker == "senior" and index > 0:
                previous = session.turns[index - 1]
                prevEnd = previous.get("endedAtMs")
                if (
                    previous.get("speaker") == "caregiver"
                    and startedAtMs is not None
                    and prevEnd is not None
                    and 0 <= startedAtMs - prevEnd <= 300000
                ):
                    responseDelayMs = startedAtMs - prevEnd
                else:
                    responseDelayMs = None
            elif speaker != "senior":
                responseDelayMs = None
            updated = {
                **existing,
                "speaker": speaker,
                "text": text,
                "startedAtMs": startedAtMs,
                "endedAtMs": endedAtMs,
                "durationMs": durationMs,
                "responseDelayMs": responseDelayMs,
                "createdAt": _now(),
            }
            session.turns[index] = updated
            session.revision += 1
            session.lastDecision = None
            session.updatedAt = updated["createdAt"]
            return deepcopy(updated)

    def applyUpdates(self, session: ConversationSession, updates: dict) -> None:
        if "persistentRisks" in updates:
            session.persistentRisks = set(updates["persistentRisks"])
        if "clarificationAttempts" in updates:
            session.clarificationAttempts = int(updates["clarificationAttempts"])
        if "lastRetryTurnCount" in updates:
            session.lastRetryTurnCount = int(updates["lastRetryTurnCount"])
        if "revision" in updates:
            session.analyzedRevision = int(updates["revision"])
        if "lastDecision" in updates:
            session.lastDecision = updates["lastDecision"]
        session.updatedAt = _now()

    def delete(self, sessionId: str) -> bool:
        with self._lock:
            return self._sessions.pop(sessionId, None) is not None
