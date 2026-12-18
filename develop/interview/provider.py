"""OpenRouter HTTP client and WAV transcription."""

import base64

import requests


class ProviderError(Exception):
    pass


def callProvider(key, path, payload):
    if not key:
        raise ProviderError("프로젝트 .env의 API_KEY를 설정하고 서버를 다시 시작하세요.")
    try:
        response = requests.post(
            "https://openrouter.ai/api/v1/" + path,
            headers={"Authorization": f"Bearer {key}"},
            json=payload,
            timeout=(7, 35),
            allow_redirects=False,
        )
        if response.status_code != 200:
            hint = {
                401: "API 키를 확인하세요.",
                402: "사용 가능한 크레딧을 확인하세요.",
                403: "모델 사용 권한과 계정 설정을 확인하세요.",
                404: "모델 이름과 제공 여부를 확인하세요.",
                429: "잠시 후 다시 시도하세요.",
            }.get(response.status_code, "모델 설정 또는 서비스 상태를 확인하세요.")
            raise ProviderError(f"OpenRouter 오류 ({response.status_code}) · {hint}")
        result = response.json()
        if not isinstance(result, dict) or result.get("error"):
            raise ProviderError("모델 응답이 올바르지 않습니다. 다시 시도하세요.")
        return result
    except (requests.RequestException, ValueError) as exc:
        raise ProviderError("OpenRouter 연결 실패. 인터넷 연결을 확인하고 다시 시도하세요.") from exc


def transcribe(key, model, wav):
    response = callProvider(key, "audio/transcriptions", {
        "model": model,
        "language": "ko",
        "input_audio": {"data": base64.b64encode(wav).decode("ascii"), "format": "wav"},
    })
    text = response.get("text")
    if not isinstance(text, str) or not 0 < len(text.strip()) <= 600:
        raise ProviderError("답변을 인식하지 못했습니다. 한 번 더 녹음해 주세요.")
    return text.strip()
