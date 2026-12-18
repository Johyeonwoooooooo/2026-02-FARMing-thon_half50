import requests

from .assets import prepare
from .server import app


if __name__ == "__main__":
    try:
        prepare()
        app.config["VISION_READY"] = True
    except (OSError, ValueError, requests.RequestException) as exc:
        print(f"입술 분석 준비 실패 ({type(exc).__name__}). 인터넷 연결 확인 후 재실행하세요.")
    print("방문 상담 데모  http://127.0.0.1:8001")
    app.run(host="127.0.0.1", port=8001, debug=False)
