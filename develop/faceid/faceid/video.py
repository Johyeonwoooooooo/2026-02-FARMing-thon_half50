"""영상 프레임 여러 장을 모아서 판정하는 로직.

한 프레임만 보고 판단하면 고개를 돌리거나 눈을 감는 순간 결과가 튄다.
그래서 최근 N프레임의 점수를 모아 '중앙값'과 '기준 통과 비율'로 판정한다.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass

import numpy as np

from .core import Gallery, SIM_THRESHOLD, FaceEngine


@dataclass
class Verdict:
    status: str  # "match" | "no_match" | "no_face" | "collecting"
    person_id: str | None = None
    score: float = 0.0
    samples: int = 0
    message: str = ""

    @property
    def ok(self) -> bool:
        return self.status == "match"

    def to_dict(self) -> dict:
        return {
            "status": self.status,
            "matched": self.ok,
            "person_id": self.person_id,
            "score": round(self.score, 4),
            "samples": self.samples,
            "message": self.message,
        }


class VideoMatcher:
    """프레임을 계속 넣으면 최근 흐름을 반영한 판정을 돌려준다."""

    def __init__(
        self,
        engine: FaceEngine,
        gallery: Gallery,
        window: int = 15,
        min_samples: int = 8,
        ratio: float = 0.7,
        threshold: float = SIM_THRESHOLD,
    ):
        self.engine = engine
        self.gallery = gallery
        self.window = window
        self.min_samples = min_samples
        self.ratio = ratio
        self.threshold = threshold
        self._buf: deque[tuple[str | None, float]] = deque(maxlen=window)
        self._miss = 0

    def reset(self) -> None:
        self._buf.clear()
        self._miss = 0

    def push(self, img: np.ndarray) -> Verdict:
        """프레임 한 장을 넣고 현재 판정을 받는다."""
        if not self.gallery.people:
            return Verdict("no_face", message="등록된 사람이 없습니다. 먼저 사진을 등록하세요.")

        emb, face = self.engine.embed_image(img)
        if emb is None:
            self._miss += 1
            # 얼굴이 3프레임 연속 안 보이면 이전 기록을 버린다 (다른 사람으로 교체 대응)
            if self._miss >= 3:
                self._buf.clear()
            return Verdict("no_face", samples=len(self._buf), message="얼굴을 찾지 못했습니다")

        self._miss = 0
        pid, score, _ = self.gallery.identify(emb)
        self._buf.append((pid, score))
        return self._judge()

    def _judge(self) -> Verdict:
        n = len(self._buf)
        if n < self.min_samples:
            return Verdict("collecting", samples=n, message=f"확인 중… ({n}/{self.min_samples}프레임)")

        scores = np.array([s for _, s in self._buf], dtype=np.float32)
        median = float(np.median(scores))

        # 사람별로 기준을 넘은 프레임 수를 센다
        counts: dict[str, int] = {}
        for pid, s in self._buf:
            if pid is not None and s >= self.threshold:
                counts[pid] = counts.get(pid, 0) + 1

        if counts:
            best_pid = max(counts, key=counts.get)
            if counts[best_pid] / n >= self.ratio:
                pid_scores = [s for p, s in self._buf if p == best_pid and s >= self.threshold]
                return Verdict(
                    "match",
                    person_id=best_pid,
                    score=float(np.median(pid_scores)),
                    samples=n,
                    message=f"{best_pid} 본인으로 확인되었습니다",
                )

        return Verdict(
            "no_match",
            person_id=max(counts, key=counts.get) if counts else None,
            score=median,
            samples=n,
            message="등록된 얼굴과 일치하지 않습니다",
        )
