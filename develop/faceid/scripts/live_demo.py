"""웹캠으로 실시간 판정하는 데모 (OpenCV 창).

사용 예:
    python develop/faceid/scripts/live_demo.py
    python develop/faceid/scripts/live_demo.py --camera 1
    python develop/faceid/scripts/live_demo.py --photo me.jpg      # 등록된 DB 없이 사진 한 장과 비교

키 조작:
    q / ESC : 종료
    r       : 판정 기록 초기화
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import cv2

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from faceid import FaceEngine, Gallery, VideoMatcher, load_image  # noqa: E402
from faceid.core import SIM_THRESHOLD  # noqa: E402

DB = Path(__file__).resolve().parent.parent / "db" / "gallery.json"

COLORS = {
    "match": (60, 200, 90),      # 초록
    "no_match": (60, 60, 220),   # 빨강
    "no_face": (160, 160, 160),  # 회색
    "collecting": (60, 180, 230) # 노랑
}


def main() -> int:
    ap = argparse.ArgumentParser(description="웹캠 실시간 얼굴 판정")
    ap.add_argument("--camera", type=int, default=0, help="카메라 번호 (기본 0)")
    ap.add_argument("--db", default=str(DB), help="갤러리 파일")
    ap.add_argument("--photo", help="이 사진과 비교 (DB 대신 사용)")
    ap.add_argument("--threshold", type=float, default=SIM_THRESHOLD)
    ap.add_argument("--width", type=int, default=960)
    args = ap.parse_args()

    engine = FaceEngine()
    gallery = Gallery(threshold=args.threshold)

    if args.photo:
        emb, face = engine.embed_image(load_image(args.photo))
        if emb is None:
            print(f"{args.photo}: 얼굴을 찾지 못했습니다")
            return 1
        gallery.add(Path(args.photo).stem, emb)
        print(f"기준 사진 등록: {args.photo}")
    else:
        gallery = Gallery.load(args.db)
        gallery.threshold = args.threshold
        if not gallery.people:
            print(f"등록된 사람이 없습니다 ({args.db})")
            print("먼저 실행하세요:  python develop/faceid/scripts/enroll.py --person kim --photo kim.jpg")
            return 1
        print(f"등록된 사람: {', '.join(gallery.people)}")

    matcher = VideoMatcher(engine, gallery, threshold=args.threshold)

    cap = cv2.VideoCapture(args.camera, cv2.CAP_DSHOW)
    if not cap.isOpened():
        print(f"카메라 {args.camera} 를 열 수 없습니다.")
        return 1

    print("q 로 종료")
    verdict = None
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                print("프레임을 읽지 못했습니다.")
                break

            frame = cv2.flip(frame, 1)  # 거울 모드
            verdict = matcher.push(frame)
            color = COLORS.get(verdict.status, (200, 200, 200))

            face = engine.largest(frame)
            if face is not None:
                x, y, w, h = face.box
                cv2.rectangle(frame, (x, y), (x + w, y + h), color, 2)

            h_frame, w_frame = frame.shape[:2]
            cv2.rectangle(frame, (0, 0), (w_frame, 74), (28, 28, 32), -1)
            cv2.putText(frame, verdict.message, (16, 32), cv2.FONT_HERSHEY_SIMPLEX,
                        0.75, color, 2, cv2.LINE_AA)
            cv2.putText(frame, f"score {verdict.score:.3f}   frames {verdict.samples}",
                        (16, 62), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (200, 200, 200), 1, cv2.LINE_AA)

            # 점수 막대
            bar_w = int(max(0.0, min(1.0, verdict.score)) * (w_frame - 32))
            cv2.rectangle(frame, (16, 80), (16 + bar_w, 88), color, -1)
            cv2.line(frame, (16 + int(args.threshold * (w_frame - 32)), 76),
                     (16 + int(args.threshold * (w_frame - 32)), 92), (255, 255, 255), 1)

            if args.width and w_frame != args.width:
                frame = cv2.resize(frame, (args.width, int(h_frame * args.width / w_frame)))

            cv2.imshow("face id demo", frame)
            key = cv2.waitKey(1) & 0xFF
            if key in (27, ord("q")):
                break
            if key == ord("r"):
                matcher.reset()
                print("초기화")
    finally:
        cap.release()
        cv2.destroyAllWindows()

    if verdict:
        print(f"최종 판정: {verdict.status} / {verdict.person_id} / {verdict.score:.3f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
