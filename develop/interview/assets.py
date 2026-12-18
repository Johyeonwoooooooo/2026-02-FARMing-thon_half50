"""Cache the pinned browser runtime and Face Landmarker next to this module."""

import hashlib
from pathlib import Path

import requests

assetsDir = Path(__file__).resolve().parent / ".cache" / "mediapipe"
runtimeUrl = "https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.32/"
modelUrl = "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/"
hashes = {
    "vision_bundle.mjs": "de83c48ff329717a27aeb528d5ef5f47f077c628a5302dc483aca5b513e7464b",
    "wasm/vision_wasm_internal.js": "6f6b86509cf9e163ea1cfec7edc8cf53732699c04781e4c21c557c1ba402310e",
    "wasm/vision_wasm_internal.wasm": "cb3ec20026a9aecc2a81a93c25630ceb5389297ddb7a5f0bd61dd09cde606b9b",
    "wasm/vision_wasm_nosimd_internal.js": "9f8fc960e363f0fb2f42f7937b97ae9cf9a5630490f71031fa90caa9bb121938",
    "wasm/vision_wasm_nosimd_internal.wasm": "924274fcd5ac8985f6570a8573e7971b7bd2d580ba1b8f3beb0ba8f95db6347c",
    "face_landmarker.task": "64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff",
}


def prepare():
    for name, digest in hashes.items():
        path = assetsDir / name
        if path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == digest:
            continue
        print(f"MediaPipe 다운로드 중 · {name}", flush=True)
        base = modelUrl if name.endswith(".task") else runtimeUrl
        response = requests.get(base + name, timeout=(8, 60))
        response.raise_for_status()
        if hashlib.sha256(response.content).hexdigest() != digest:
            raise ValueError(f"MediaPipe 파일 무결성 검사 실패 · {name}")
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(response.content)
