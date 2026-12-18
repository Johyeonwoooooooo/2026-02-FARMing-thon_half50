// Times are seconds on the same AudioContext clock. The thresholds are demo
// heuristics for energy and relative lip motion, not speaker identification.
export function mouthSample(faces, width, height, t) {
  if (faces.length !== 1) return {t, count: faces.length};
  const p = faces[0];
  const dist = (a, b) => Math.hypot(
    (p[a].x - p[b].x) * width, (p[a].y - p[b].y) * height
  );
  const span = dist(61, 291);
  return span > 8 ? {t, count: 1, gap: dist(13, 14) / span} : {t, count: 0};
}

export function summarize(audio, faces) {
  const levels = audio.map(a => a.rms).sort((a, b) => a - b);
  const floor = levels[Math.floor(levels.length * 0.15)] || 0;
  const threshold = Math.max(0.008, Math.min(floor * 2.5, 0.035));
  const voiced = audio.filter(a => a.rms >= threshold);
  let tracked = 0, moving = 0;
  for (const {t} of voiced) {
    const nearby = faces.filter(frame => Math.abs(frame.t - t) <= 0.15);
    const gaps = nearby.filter(f => f.count === 1).map(f => f.gap);
    if (gaps.length < 2 || gaps.length !== nearby.length) continue;
    tracked++;
    if (Math.max(...gaps) - Math.min(...gaps) >= 0.035) moving++;
  }
  const stats = {voiced: voiced.length, tracked, moving};
  if (voiced.length < 3) return {...stats, label: "음성이 작거나 짧아요", weak: true};
  if (faces.some(f => f.count > 1)) return {...stats, label: "얼굴이 여러 명 보여요", weak: true};
  if (tracked < 3 || tracked / voiced.length < 0.6) {
    return {...stats, label: "입술 관찰 구간 부족", weak: true};
  }
  const percent = Math.round(100 * moving / tracked);
  return {...stats, label: "소리와 입술 움직임 겹침 " + percent + "%", weak: percent < 35};
}

export function encodeWav(pcm) {
  const buffer = new ArrayBuffer(44 + pcm.length * 2);
  const view = new DataView(buffer);
  const label = (at, s) => [...s].forEach((c, i) => view.setUint8(at + i, c.charCodeAt(0)));
  label(0, "RIFF");
  view.setUint32(4, 36 + pcm.length * 2, true);
  label(8, "WAVEfmt ");
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);
  view.setUint16(22, 1, true);
  view.setUint32(24, 16000, true);
  view.setUint32(28, 32000, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  label(36, "data");
  view.setUint32(40, pcm.length * 2, true);
  for (let i = 0; i < pcm.length; i++) {
    view.setInt16(44 + i * 2, Math.max(-1, Math.min(1, pcm[i])) * 32767, true);
  }
  return buffer;
}
