import {mouthSample, summarize, encodeWav} from "./signals.js";

const video = document.querySelector("#video");
const overlay = document.querySelector("#overlay");
const faceStatus = document.querySelector("#faceStatus");
const warning = document.querySelector("#deviceError");
const meter = document.querySelector("#audioBar");
const mouth = document.querySelector("#mouthBar");

function warn(text) {
  warning.hidden = !text;
  warning.textContent = text;
}

async function createTracker() {
  const {FilesetResolver, FaceLandmarker} = await import("/vision/vision_bundle.mjs");
  return FaceLandmarker.createFromOptions(await FilesetResolver.forVisionTasks("/vision/wasm"), {
    baseOptions: {modelAssetPath: "/vision/face_landmarker.task", delegate: "CPU"},
    runningMode: "VIDEO",
    numFaces: 2
  });
}

function renderLips(points) {
  const pen = overlay.getContext("2d");
  pen.clearRect(0, 0, overlay.width, overlay.height);
  if (!points) return;
  pen.fillStyle = "#6bffcd";
  for (const i of [61, 291, 13, 14, 82, 87, 312, 317]) {
    pen.beginPath();
    pen.arc(points[i].x * overlay.width, points[i].y * overlay.height, 2.1, 0, 2 * Math.PI);
    pen.fill();
  }
}

export class Devices {
  constructor(onFinish, onDisconnect) {
    this.onFinish = onFinish;
    this.onDisconnect = onDisconnect;
  }

  async connect() {
    if (!navigator.mediaDevices || !window.AudioWorkletNode) {
      throw Error("localhost 또는 127.0.0.1에서 최신 Chrome이나 Edge로 열어 주세요.");
    }
    warn("");
    const audio = {echoCancellation: true, noiseSuppression: true, channelCount: 1};
    const ctx = this.ctx = new AudioContext({sampleRate: 16000});
    await ctx.resume();
    await ctx.audioWorklet.addModule("/static/recorder.js");
    if (ctx !== this.ctx) return;
    let stream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({audio, video: {width: 640, height: 480}});
    } catch {
      if (ctx !== this.ctx) return;
      try {
        stream = await navigator.mediaDevices.getUserMedia({audio});
      } catch {
        throw Error("마이크를 연결할 수 없습니다. 브라우저 권한을 확인하거나 직접 입력해 주세요.");
      }
    }
    if (ctx !== this.ctx) {
      stream.getTracks().forEach(track => track.stop());
      return;
    }
    this.stream = stream;
    for (const track of stream.getTracks()) track.onended = this.onDisconnect;
    this.recorder = new AudioWorkletNode(ctx, "answer-recorder");
    ctx.createMediaStreamSource(stream).connect(this.recorder).connect(ctx.destination);
    this.recorder.port.onmessage = ({data}) => {
      if (data.pcm) {
        if (!this.recording) return;
        this.recording = false;
        this.onFinish(encodeWav(data.pcm), summarize(this.audio, this.faces));
        this.audio = this.faces = null;
      } else {
        meter.style.width = Math.min(100, data.rms * 750) + "%";
        if (this.recording && data.recording) this.audio.push(data);
      }
    };
    if (!stream.getVideoTracks().length) {
      warn("카메라를 사용할 수 없어 음성만 녹음합니다.");
      return;
    }
    video.srcObject = stream;
    faceStatus.textContent = "입술 분석 준비 중";
    try {
      await video.play();
      video.hidden = false;
      document.querySelector("#standby").hidden = true;
      const tracker = await createTracker();
      if (ctx !== this.ctx) return tracker.close();
      this.tracker = tracker;
      this.track();
    } catch {
      if (ctx === this.ctx) this.noTracking();
    }
  }

  noTracking() {
    renderLips(null);
    faceStatus.textContent = "입술 분석 꺼짐";
    mouth.style.width = "0";
    warn("MediaPipe를 실행할 수 없어 음성만 사용합니다. 모델과 브라우저를 확인하세요.");
  }

  track() {
    let last = -1, previous = null;
    const frame = (now) => {
      if (!this.tracker) return;
      if (video.readyState >= 2 && video.currentTime - last >= 0.055) {
        last = video.currentTime;
        const t = this.ctx.currentTime;
        const {videoWidth: w, videoHeight: h} = video;
        if (overlay.width !== w || overlay.height !== h) {
          overlay.width = w;
          overlay.height = h;
        }
        let faces;
        try {
          faces = this.tracker.detectForVideo(video, now).faceLandmarks;
        } catch {
          this.noTracking();
          return;
        }
        const sample = mouthSample(faces, w, h, t);
        if (this.recording) this.faces.push(sample);
        faceStatus.textContent = ["얼굴 찾는 중", "한 명 감지", "여러 명 감지"][sample.count];
        const delta = previous != null && sample.gap != null ? Math.abs(sample.gap - previous) : 0;
        mouth.style.width = Math.min(100, delta * 850) + "%";
        previous = sample.gap;
        renderLips(sample.count === 1 ? faces[0] : null);
      }
      this.animation = requestAnimationFrame(frame);
    };
    this.animation = requestAnimationFrame(frame);
  }

  start() {
    this.audio = [];
    this.faces = [];
    this.recording = true;
    this.recorder.port.postMessage("start");
  }

  stop() {
    this.recorder.port.postMessage("finish");
  }

  cancel() {
    this.recording = false;
    this.audio = this.faces = null;
    this.recorder?.port.postMessage("cancel");
  }

  disconnect() {
    this.cancel();
    this.stream?.getTracks().forEach(track => track.stop());
    this.stream = null;
    this.recorder?.port.close();
    this.recorder = null;
    this.ctx?.close();
    this.ctx = null;
    cancelAnimationFrame(this.animation);
    this.tracker?.close();
    this.tracker = null;
    video.srcObject = null;
    video.hidden = true;
    document.querySelector("#standby").hidden = false;
    renderLips(null);
    warn("");
    faceStatus.textContent = "카메라 꺼짐";
    meter.style.width = mouth.style.width = "0";
  }
}
