// Keep capture off the main thread while Face Landmarker is running.
class AnswerRecorder extends AudioWorkletProcessor {
  constructor() {
    super();
    this.energy = 0;
    this.n = 0;
    this.port.onmessage = ({data}) => {
      if (data === "start") {
        this.pcm = new Float32Array(sampleRate * 30);
        this.cursor = 0;
        this.n = this.energy = 0;
      } else if (data === "finish") {
        this.finish();
      } else if (data === "cancel") {
        this.pcm = null;
      }
    };
  }

  finish() {
    if (!this.pcm) return;
    const pcm = this.pcm.slice(0, this.cursor);
    this.pcm = null;
    this.port.postMessage({pcm}, [pcm.buffer]);
  }

  process(inputs) {
    const channel = inputs[0][0];
    if (!channel) return true;
    for (let i = 0; i < channel.length; i++) {
      const value = channel[i];
      this.energy += value * value;
      if (++this.n >= sampleRate / 20) {
        this.port.postMessage({
          rms: Math.sqrt(this.energy / this.n),
          t: currentTime + (i - this.n / 2) / sampleRate,
          recording: !!this.pcm
        });
        this.n = this.energy = 0;
      }
      if (this.pcm) {
        this.pcm[this.cursor++] = value;
        if (this.cursor === this.pcm.length) this.finish();
      }
    }
    return true;
  }
}
registerProcessor("answer-recorder", AnswerRecorder);
