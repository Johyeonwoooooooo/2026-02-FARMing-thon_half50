"""얼굴 검출(YuNet) + 얼굴 임베딩(SFace) + 갤러리 비교.

핵심 개념
---------
1. YuNet  : 사진/영상에서 얼굴 위치와 눈·코·입 좌표 5개를 찾는다.
2. SFace  : 찾은 얼굴을 128개 숫자(임베딩)로 바꾼다.
3. 비교   : 두 임베딩의 코사인 유사도를 잰다. 1.0에 가까울수록 같은 사람.

임계값(threshold) 기본 0.43은 SFace 기본값(0.363)보다 엄격한 값이다.
LFW 전체 데이터에서 FMR ≤ 0.01%, FNMR ≤ 1% 목표를 동시에 만족하는 권장값(0.43)을 적용했다.
복지 서비스는 '타인을 본인으로 잘못 인정'하는 쪽이 더 위험하므로 높게 잡았다.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np

from .models import model_path

# 같은 사람으로 판정하는 코사인 유사도 기준
SIM_THRESHOLD = 0.43
# 검출 신뢰도 하한 (이보다 낮으면 얼굴로 취급하지 않음)
DETECT_SCORE = 0.80


def decode_image(data: bytes) -> np.ndarray:
    """바이트(업로드/프레임)를 BGR 이미지로 변환."""
    buf = np.frombuffer(data, dtype=np.uint8)
    img = cv2.imdecode(buf, cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("이미지를 읽을 수 없습니다 (지원하지 않는 형식이거나 손상됨)")
    return img


def load_image(path: str | Path) -> np.ndarray:
    """한글 경로에서도 안전하게 이미지 읽기."""
    return decode_image(Path(path).read_bytes())


@dataclass
class Face:
    """검출된 얼굴 하나."""

    box: tuple[int, int, int, int]  # x, y, w, h
    score: float  # 검출 신뢰도
    row: np.ndarray  # YuNet 원본 15개 값 (정렬에 필요)

    @property
    def area(self) -> int:
        return self.box[2] * self.box[3]


class FaceEngine:
    """검출기와 인식기를 감싼 얇은 래퍼."""

    def __init__(self, input_size: tuple[int, int] = (320, 320), detect_score: float = DETECT_SCORE):
        self._det = cv2.FaceDetectorYN.create(
            model_path("detector"), "", input_size, detect_score, 0.3, 5000
        )
        self._rec = cv2.FaceRecognizerSF.create(model_path("recognizer"), "")

    def detect(self, img: np.ndarray) -> list[Face]:
        """이미지 안의 모든 얼굴을 큰 것부터 정렬해 돌려준다."""
        h, w = img.shape[:2]
        self._det.setInputSize((w, h))
        _, faces = self._det.detect(img)
        if faces is None or len(faces) == 0:
            return []

        out: list[Face] = []
        for row in faces:
            row = np.asarray(row, dtype=np.float32).ravel()
            x, y, bw, bh = row[:4]
            out.append(
                Face(
                    box=(int(x), int(y), int(bw), int(bh)),
                    score=float(row[14]),
                    row=row,
                )
            )
        out.sort(key=lambda f: f.area, reverse=True)
        return out

    def largest(self, img: np.ndarray) -> Face | None:
        """가장 큰 얼굴 하나 (영상에서는 화면 가까이 있는 사람이 주인공)."""
        faces = self.detect(img)
        return faces[0] if faces else None

    def embed(self, img: np.ndarray, face: Face) -> np.ndarray:
        """얼굴을 128차원 임베딩으로 변환."""
        aligned = self._rec.alignCrop(img, face.row)
        feat = self._rec.feature(aligned)
        return np.asarray(feat, dtype=np.float32).ravel()

    def similarity(self, a: np.ndarray, b: np.ndarray) -> float:
        """두 임베딩의 코사인 유사도 (-1 ~ 1)."""
        fa = np.asarray(a, dtype=np.float32).reshape(1, -1)
        fb = np.asarray(b, dtype=np.float32).reshape(1, -1)
        return float(self._rec.match(fa, fb, cv2.FaceRecognizerSF_FR_COSINE))

    # 편의 함수 ------------------------------------------------------------
    def embed_image(self, img: np.ndarray) -> tuple[np.ndarray | None, Face | None]:
        """이미지에서 가장 큰 얼굴의 임베딩을 뽑는다."""
        face = self.largest(img)
        if face is None:
            return None, None
        return self.embed(img, face), face


@dataclass
class Gallery:
    """등록된 사람들의 임베딩 저장소.

    원본 사진은 저장하지 않고 임베딩(숫자)만 보관한다.
    한 사람당 여러 장을 넣을수록 조명/각도 변화에 강해진다.
    """

    threshold: float = SIM_THRESHOLD
    people: dict[str, list[np.ndarray]] = field(default_factory=dict)

    def add(self, person_id: str, embedding: np.ndarray) -> None:
        self.people.setdefault(person_id, []).append(np.asarray(embedding, dtype=np.float32).ravel())

    def __len__(self) -> int:
        return len(self.people)

    def match(self, embedding: np.ndarray) -> tuple[str | None, float]:
        """가장 비슷한 사람과 그 점수."""
        best_id, best_score = None, -1.0
        for pid, embs in self.people.items():
            for e in embs:
                s = float(np.dot(embedding, e) / (np.linalg.norm(embedding) * np.linalg.norm(e) + 1e-9))
                if s > best_score:
                    best_id, best_score = pid, s
        return best_id, best_score

    def identify(self, embedding: np.ndarray) -> tuple[str | None, float, bool]:
        """(사람, 점수, 기준 통과 여부)."""
        pid, score = self.match(embedding)
        return pid, score, score >= self.threshold

    # 저장/불러오기 --------------------------------------------------------
    def save(self, path: str | Path) -> None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "threshold": self.threshold,
            "people": {pid: [np.round(e, 6).tolist() for e in embs] for pid, embs in self.people.items()},
        }
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    @classmethod
    def load(cls, path: str | Path) -> "Gallery":
        path = Path(path)
        if not path.exists():
            return cls()
        data = json.loads(path.read_text(encoding="utf-8"))
        g = cls(threshold=float(data.get("threshold", SIM_THRESHOLD)))
        for pid, embs in data.get("people", {}).items():
            for e in embs:
                g.add(pid, np.asarray(e, dtype=np.float32))
        return g
