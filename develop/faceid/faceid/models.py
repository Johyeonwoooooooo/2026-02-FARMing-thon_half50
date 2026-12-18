"""ONNX 모델 파일 경로 관리 + 없으면 자동 다운로드."""

from __future__ import annotations

import os
import urllib.request
from pathlib import Path

DEFAULT_DIR = Path(__file__).resolve().parent.parent / "models"
MODEL_DIR = Path(os.environ.get("FACEID_MODEL_DIR", DEFAULT_DIR))

_BASE = "https://github.com/opencv/opencv_zoo/raw/main/models"

FILES = {
    # (파일명, 다운로드 URL, 대략적인 크기)
    "detector": (
        "face_detection_yunet_2023mar.onnx",
        f"{_BASE}/face_detection_yunet/face_detection_yunet_2023mar.onnx",
        232_589,
    ),
    "recognizer": (
        "face_recognition_sface_2021dec.onnx",
        f"{_BASE}/face_recognition_sface/face_recognition_sface_2021dec.onnx",
        38_685_688,
    ),
}

_MIN_BYTES = 100_000


def _download(name: str, url: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    print(f"[models] 내려받는 중: {name}")
    with urllib.request.urlopen(url, timeout=180) as resp, open(tmp, "wb") as fp:
        fp.write(resp.read())
    tmp.replace(dest)
    print(f"[models] 완료: {dest}")


def model_path(kind: str) -> str:
    """'detector' 또는 'recognizer' 모델의 로컬 경로를 돌려준다."""
    if kind not in FILES:
        raise KeyError(f"알 수 없는 모델: {kind}")
    name, url, _ = FILES[kind]
    dest = MODEL_DIR / name
    if not dest.exists() or dest.stat().st_size < _MIN_BYTES:
        _download(name, url, dest)
    return str(dest)
