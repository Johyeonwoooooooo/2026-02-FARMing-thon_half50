import {Devices} from "./devices.js";

const el = id => document.getElementById(id);
const questions = JSON.parse(el("questions").textContent);
const services = JSON.parse(el("services").textContent);
const steps = ["name", "benefit", "understanding", "intent"];
const titles = ["성명 대조", "희망 서비스 확인", "설명 내용 확인", "신청 의사 확인"];
const states = {clear: "답변 일치", unclear: "추가 확인 필요", mistaken: "다시 설명해 주세요",
  decline: "신청 거절", defer: "결정 보류"};
const hints = [
  "이름을 먼저 알려주지 말고, 어르신이 직접 답하도록 기다려 주세요.",
  "제도 이름을 정확히 몰라도 괜찮아요. 원하는 도움을 편하게 말씀하시도록 해 주세요.",
  "위 내용을 먼저 설명한 뒤, 어르신이 직접 이해한 내용을 들어 주세요.",
  "거절하거나 나중에 결정할 수 있다고 안내한 뒤, 본인의 뜻을 확인해 주세요."
];
const answer = el("answer");
const service = el("benefit");
const consent = el("consent");
const devices = new Devices(finishRecording, disconnected);
const history = [];
let stage = 0, result = null, signal = null, busy = false, timer, requestInFlight;
const step = () => steps[stage];

function message(text = "", error = false) {
  el("message").textContent = text;
  el("message").hidden = !text;
  el("message").classList.toggle("warning", error);
}

function refresh() {
  const recording = devices.recording;
  const locked = busy || recording;
  const complete = !el("summary").hidden;
  const declined = ["decline", "defer"].includes(result?.state);
  el("record").classList.toggle("recording", !!recording);
  if (!recording) el("record").querySelector("span").textContent = "답변 녹음";
  el("record").disabled = busy || declined;
  el("cancel").hidden = !recording;
  el("connect").disabled = locked || complete || declined;
  el("connect").querySelector("span").textContent = devices.stream ? "연결 해제" : "기기 연결";
  el("name").disabled = locked || stage > 0 || complete;
  service.disabled = locked || stage > 1 || complete || declined;
  answer.disabled = el("example").disabled = locked || declined;
  el("review").disabled = locked || !answer.value.trim();
  el("review").hidden = !!result;
  el("result").hidden = !result;
  el("retry").hidden = !result || declined;
  el("next").hidden = !result;
  el("next").textContent = result?.state === "clear"
    ? (stage === 3 ? "복지사 확인 후 요약 보기" : "복지사 확인 후 다음")
    : (declined ? "상담 종료" : "보류하고 종료");
  document.querySelectorAll(".steps li").forEach((li, i) => {
    li.classList.toggle("current", i === stage && !complete);
    li.classList.toggle("done", i < stage || (complete && i === stage && history[i]?.state === "clear"));
    li.firstElementChild.textContent = li.classList.contains("done") ? "✓" : i + 1;
  });
}

function setSignal(stats = null) {
  signal = stats;
  el("signal").classList.toggle("warning", !!stats?.weak);
  el("signal").textContent = stats
    ? stats.label + (stats.weak ? " · 현장에서 발화자를 확인해 주세요." : " · 발화자 확인은 별도로 필요합니다.")
    : "녹음하면 소리와 입술 움직임이 겹친 구간을 표시합니다.";
}

function setAnswer(text, origin, stats = null) {
  result = null;
  if (answer.value !== text) answer.value = text;
  el("source").textContent = origin;
  setSignal(stats);
  message();
  refresh();
}

function showQuestion() {
  el("stage").textContent = "0" + (stage + 1) + "  /  " + titles[stage];
  el("guide").hidden = stage !== 2;
  el("guide").textContent = service.value + " 안내 · " + services[service.value].guide;
  el("prompt").textContent = questions[step()].replace("{benefit}", service.value);
  el("hint").textContent = hints[stage];
  setAnswer("", "");
}

function hasConsent() {
  if (consent.checked) return true;
  consent.focus();
  consent.closest("section").classList.add("attention");
  message("먼저 참여자에게 안내하고 아래 동의 확인란을 선택해 주세요.", true);
  return false;
}

async function post(path, body, type = "application/json") {
  const controller = requestInFlight = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 48000);
  try {
    const response = await fetch("/api/" + path, {
      method: "POST", headers: {"X-Interview": "1", "Content-Type": type},
      body, signal: controller.signal
    });
    if (response.status === 403) throw Error("로컬 주소로 다시 접속해 주세요.");
    const data = await response.json();
    if (!response.ok) throw Error(data.error || "다시 시도하세요.");
    return data;
  } catch (err) {
    if (err.name === "AbortError") throw Error("요청이 중단되었습니다. 다시 시도해 주세요.");
    if (err instanceof TypeError) throw Error("로컬 서버에 연결할 수 없습니다.");
    throw err;
  } finally {
    clearTimeout(timeout);
    requestInFlight = null;
  }
}

async function connect() {
  if (!hasConsent()) return;
  busy = true;
  refresh();
  message("카메라와 마이크를 준비하고 있습니다. 브라우저 권한을 확인해 주세요.");
  try {
    await devices.connect();
    message();
  } catch (err) {
    devices.disconnect();
    message(err.message, true);
  } finally {
    busy = false;
    refresh();
  }
}

function disconnected() {
  clearInterval(timer);
  devices.disconnect();
  message("기기 연결이 끊겨 녹음을 중단했습니다. 다시 연결해 주세요.", true);
  refresh();
}

el("connect").onclick = () => {
  if (!devices.stream) return connect();
  devices.disconnect();
  refresh();
};

el("cancel").onclick = () => {
  clearInterval(timer);
  devices.cancel();
  message("녹음을 취소했습니다. 녹음한 음성은 전송되지 않았습니다.");
  refresh();
};

el("record").onclick = async () => {
  if (devices.recording) {
    devices.stop();
    return;
  }
  if (!hasConsent()) return;
  if (!devices.stream) await connect();
  if (!devices.stream || !consent.checked) return;
  setAnswer("", "");
  devices.start();
  const start = Date.now();
  const tick = () => {
    const sec = Math.min(30, Math.floor((Date.now() - start) / 1000));
    el("record").querySelector("span").textContent =
      "녹음 종료  ·  00:" + String(sec).padStart(2, "0") + " / 00:30";
  };
  tick();
  timer = setInterval(tick, 250);
  refresh();
};

async function finishRecording(wav, stats) {
  clearInterval(timer);
  setSignal(stats);
  if (wav.byteLength < 8044 || stats.voiced < 3) {
    message("인식할 소리가 부족합니다. 마이크를 가깝게 두고 다시 녹음하거나 직접 입력해 주세요.", true);
    refresh();
    return;
  }
  busy = true;
  refresh();
  message("한국어 음성을 글로 옮기고 있습니다…");
  try {
    const {text} = await post("transcribe", wav, "audio/wav");
    setAnswer(text, "음성 인식", stats);
    message("인식한 내용을 확인하고 ‘답변 검토’를 눌러 주세요.");
  } catch (err) {
    message(err.message, true);
  } finally {
    busy = false;
    refresh();
  }
}

el("review").onclick = async () => {
  if (!hasConsent() || !answer.value.trim()) return;
  busy = true;
  refresh();
  message(stage === 0 ? "성명을 대조하고 있습니다…" : "AI가 답변의 근거를 찾고 있습니다…");
  try {
    result = await post("review", JSON.stringify({
      step: step(), text: answer.value.trim(), benefit: service.value,
      name: stage === 0 ? el("name").value.trim() : undefined
    }));
    el("verdict").textContent = (stage === 0 ? "성명 대조" : "AI 검토") + " · " + states[result.state];
    el("result").classList.toggle("caution", result.state !== "clear");
    el("reason").textContent = result.reason;
    el("evidence").textContent = "“" + result.evidence + "”";
    el("follow").textContent = result.follow_up ? "추천 질문 · " + result.follow_up : "";
    el("signalReview").hidden = !signal?.weak;
    el("signalReview").textContent = signal?.weak
      ? signal.label + " · 어르신이 직접 답하셨는지 현장에서 확인해 주세요." : "";
    if (["decline", "defer"].includes(result.state)) devices.disconnect();
    message();
  } catch (err) {
    message(err.message, true);
  } finally {
    busy = false;
    refresh();
    if (result) el("next").scrollIntoView({block: "nearest"});
  }
};

el("next").onclick = () => {
  if (!result || busy) return;
  history.push({...result, text: answer.value, origin: el("source").textContent, signal});
  if (result.state === "clear" && stage < 3) {
    stage++;
    showQuestion();
    el("prompt").focus();
    return;
  }
  devices.disconnect();
  el("interview").hidden = true;
  el("summary").hidden = false;
  el("summaryTitle").textContent = result.state === "clear" ? "문답 검토를 마쳤습니다" :
    result.state === "decline" ? "신청을 원하지 않으셨어요" : "신청을 보류했습니다";
  history.forEach((item, index) => {
    const row = document.createElement("div");
    const title = document.createElement("strong");
    title.textContent = titles[index] + " · " + states[item.state];
    const details = document.createElement("p");
    details.textContent = item.origin + (item.signal ? " · " + item.signal.label : "");
    if (item.signal?.weak) {
      details.className = "warning";
      details.textContent += " · 발화자 별도 확인 필요";
    }
    row.append(title, document.createElement("br"), item.text, details);
    el("history").append(row);
  });
  refresh();
  el("summaryTitle").focus();
};

el("example").onclick = () => setAnswer([
  "저는 " + el("name").value.trim() + "입니다.",
  service.value + " 신청하려고 왔어요.",
  services[service.value].sample,
  "제가 지금 " + service.value + " 신청을 진행할게요."
][stage], "시연 예시");
answer.oninput = () => setAnswer(answer.value, signal ? "음성 인식 후 수정" : "직접 입력", signal);
el("retry").onclick = () => { setAnswer("", ""); answer.focus(); };
el("name").oninput = showQuestion;
service.onchange = () => setAnswer(answer.value, el("source").textContent, signal);
consent.onchange = () => {
  consent.closest("section").classList.remove("attention");
  message();
  if (!consent.checked) {
    requestInFlight?.abort();
    clearInterval(timer);
    devices.disconnect();
    refresh();
  }
};
function reset() {
  requestInFlight?.abort();
  devices.disconnect();
  el("name").value = "김영수";
  answer.value = "";
  consent.checked = false;
  location.reload();
}
el("resetSession").onclick = () => {
  if ((!history.length && !devices.recording && !answer.value && !busy) ||
    confirm("현재 상담 내용을 지우고 새 상담을 시작할까요?")) reset();
};
el("finish").onclick = reset;
window.addEventListener("pagehide", () => {
  clearInterval(timer);
  devices.disconnect();
});
showQuestion();
