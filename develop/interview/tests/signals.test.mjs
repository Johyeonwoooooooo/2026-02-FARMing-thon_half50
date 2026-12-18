import test from "node:test";
import assert from "node:assert/strict";
import {encodeWav, mouthSample, summarize} from "../static/signals.js";

const audio = Array.from({length: 40}, (_, i) => ({t: i / 20, rms: i < 20 ? 0.09 : 0}));
const faces = audio.map(({t}, i) => ({t, count: 1, gap: i % 2 ? 0.2 : 0.03}));

test("distinguishes simultaneous movement from static or delayed movement", () => {
  assert.equal(summarize(audio, faces).weak, false);
  const still = faces.map(f => ({...f, gap: 0.2}));
  assert.equal(summarize(audio, still).moving, 0);
  const late = faces.map((f, i) => i < 23 ? still[i] : f);
  assert.equal(summarize(audio, late).weak, true);
});

test("multiple faces, missing landmarks and silence signal uncertainty", () => {
  assert.equal(summarize(audio, [...faces, {t: 0.1, count: 2}]).weak, true);
  assert.equal(summarize(audio, []).weak, true);
  assert.equal(summarize(audio.slice(20), faces).voiced, 0);
  assert.equal(mouthSample([[], []], 640, 480, 0).count, 2);
});

test("mouth ratio accounts for non-square video", () => {
  const points = {13: {x: 0.5, y: 0.4}, 14: {x: 0.5, y: 0.5},
    61: {x: 0.4, y: 0.4}, 291: {x: 0.6, y: 0.4}};
  assert.ok(Math.abs(mouthSample([points], 640, 480, 0).gap - 0.375) < 1e-6);
});

test("audio is mono 16 kHz PCM, clipped at the signed 16-bit limit", () => {
  const wav = new DataView(encodeWav([0, -2, 2]));
  assert.equal(wav.getUint16(22, true), 1);
  assert.equal(wav.getUint32(24, true), 16000);
  assert.equal(wav.getUint32(40, true), 6);
  assert.equal(wav.getInt16(46, true), -32767);
  assert.equal(wav.getInt16(48, true), 32767);
});
