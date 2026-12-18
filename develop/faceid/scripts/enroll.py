"""사진으로 사람 등록하기.

사용 예:
    python develop/faceid/scripts/enroll.py --person kim --photo kim1.jpg kim2.jpg
    python develop/faceid/scripts/enroll.py --list
    python develop/faceid/scripts/enroll.py --delete kim
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from faceid import FaceEngine, Gallery, load_image  # noqa: E402
from faceid.core import SIM_THRESHOLD  # noqa: E402

DB = Path(__file__).resolve().parent.parent / "db" / "gallery.json"


def main() -> int:
    ap = argparse.ArgumentParser(description="얼굴 등록")
    ap.add_argument("--person", help="사람 ID (예: kim, 900101-1234567)")
    ap.add_argument("--photo", nargs="+", help="등록할 사진 경로 (여러 장 권장)")
    ap.add_argument("--db", default=str(DB), help="갤러리 파일 경로")
    ap.add_argument("--threshold", type=float, default=SIM_THRESHOLD, help="동일인 판정 기준")
    ap.add_argument("--list", action="store_true", help="등록된 사람 목록 보기")
    ap.add_argument("--delete", help="해당 사람 삭제")
    args = ap.parse_args()

    gallery = Gallery.load(args.db)

    if args.list:
        if not gallery.people:
            print("등록된 사람이 없습니다.")
        for pid, embs in gallery.people.items():
            print(f"- {pid}: 사진 {len(embs)}장")
        return 0

    if args.delete:
        if gallery.people.pop(args.delete, None) is None:
            print(f"'{args.delete}' 는 등록되어 있지 않습니다.")
            return 1
        gallery.save(args.db)
        print(f"'{args.delete}' 삭제 완료")
        return 0

    if not args.person or not args.photo:
        ap.error("--person 과 --photo 가 필요합니다 (또는 --list / --delete)")

    gallery.threshold = args.threshold
    engine = FaceEngine()
    added = 0

    for p in args.photo:
        path = Path(p)
        if not path.exists():
            print(f"[건너뜀] 파일 없음: {p}")
            continue
        try:
            img = load_image(path)
        except ValueError as e:
            print(f"[건너뜀] {p}: {e}")
            continue

        emb, face = engine.embed_image(img)
        if emb is None:
            print(f"[건너뜀] {p}: 얼굴을 찾지 못했습니다")
            continue

        pid, score = gallery.match(emb)
        if pid is not None and score >= gallery.threshold and pid != args.person:
            print(f"[주의] {p}: 이미 '{pid}' (유사도 {score:.3f}) 로 등록된 얼굴과 비슷합니다")

        gallery.add(args.person, emb)
        added += 1
        print(f"[등록] {p} → {args.person} (검출 {face.score:.2f})")

    if added == 0:
        print("등록된 사진이 없습니다.")
        return 1

    gallery.save(args.db)
    print(f"\n완료: '{args.person}' 사진 {added}장 추가 → {args.db}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
