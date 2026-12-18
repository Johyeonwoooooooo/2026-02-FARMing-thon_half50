"""사진 두 장을 비교해서 같은 사람인지 확인 (카메라 없이 테스트용).

사용 예:
    python develop/faceid/scripts/verify_photo.py a.jpg b.jpg
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from faceid import FaceEngine, load_image  # noqa: E402
from faceid.core import SIM_THRESHOLD  # noqa: E402


def main() -> int:
    if len(sys.argv) < 3:
        print("사용법: python develop/faceid/scripts/verify_photo.py <사진1> <사진2>")
        return 2

    engine = FaceEngine()
    embs = []
    for p in sys.argv[1:3]:
        img = load_image(p)
        emb, face = engine.embed_image(img)
        if emb is None:
            print(f"{p}: 얼굴을 찾지 못했습니다")
            return 1
        print(f"{p}: 얼굴 검출 완료 (검출 신뢰도 {face.score:.2f})")
        embs.append(emb)

    score = engine.similarity(embs[0], embs[1])
    same = score >= SIM_THRESHOLD
    print(f"\n코사인 유사도: {score:.4f}  (기준 {SIM_THRESHOLD})")
    print("판정:", "동일인" if same else "다른 사람")
    return 0 if same else 1


if __name__ == "__main__":
    raise SystemExit(main())
