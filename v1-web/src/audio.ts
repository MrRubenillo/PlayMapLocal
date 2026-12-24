export class SoundEngine {
  private ctx: AudioContext | null = null;
  private compressor: DynamicsCompressorNode | null = null;
  private enabled = true;

  setEnabled(enabled: boolean): void {
    this.enabled = enabled;
  }

  private getOutputNodes(): { ctx: AudioContext; destination: AudioNode } | null {
    if (!this.enabled) {
      return null;
    }
    if (!this.ctx) {
      const AudioCtx =
        window.AudioContext ||
        (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
      if (!AudioCtx) {
        return null;
      }
      this.ctx = new AudioCtx();
      const comp = this.ctx.createDynamicsCompressor();
      comp.threshold.setValueAtTime(-6, this.ctx.currentTime);
      comp.knee.setValueAtTime(6, this.ctx.currentTime);
      comp.ratio.setValueAtTime(12, this.ctx.currentTime);
      comp.attack.setValueAtTime(0.003, this.ctx.currentTime);
      comp.release.setValueAtTime(0.15, this.ctx.currentTime);
      comp.connect(this.ctx.destination);
      this.compressor = comp;
    }
    if (this.ctx.state === 'suspended') {
      void this.ctx.resume();
    }
    return {
      ctx: this.ctx,
      destination: this.compressor ?? this.ctx.destination,
    };
  }

  private playTone(
    freq: number,
    durationSec: number,
    delaySec = 0,
    type: OscillatorType = 'triangle',
    peakGain = 0.8,
    cutoffHz = 2800
  ): void {
    const nodes = this.getOutputNodes();
    if (!nodes) {
      return;
    }
    const { ctx, destination } = nodes;
    const startTime = ctx.currentTime + delaySec;
    const osc = ctx.createOscillator();
    const filter = ctx.createBiquadFilter();
    const gain = ctx.createGain();

    osc.type = type;
    osc.frequency.setValueAtTime(freq, startTime);

    filter.type = 'lowpass';
    filter.frequency.setValueAtTime(cutoffHz, startTime);
    filter.Q.setValueAtTime(0.8, startTime);

    gain.gain.setValueAtTime(0.0001, startTime);
    gain.gain.exponentialRampToValueAtTime(peakGain, startTime + 0.014);
    gain.gain.exponentialRampToValueAtTime(0.0001, startTime + durationSec);

    osc.connect(filter);
    filter.connect(gain);
    gain.connect(destination);

    osc.start(startTime);
    osc.stop(startTime + durationSec + 0.02);
  }

  playTick(level = 0): void {
    const freqs = [523.25, 659.25, 783.99];
    const freq = freqs[Math.max(0, Math.min(freqs.length - 1, level))];
    this.playTone(freq, 0.09, 0, 'triangle', 0.72, 3200);
  }

  playCorrect(): void {
    this.playTone(523.25, 0.14, 0, 'square', 0.76, 2400);
    this.playTone(659.25, 0.14, 0.075, 'square', 0.78, 2500);
    this.playTone(783.99, 0.15, 0.15, 'square', 0.82, 2600);
    this.playTone(1046.5, 0.34, 0.225, 'triangle', 0.88, 3600);
  }

  playIncorrect(): void {
    this.playTone(329.63, 0.2, 0, 'square', 0.8, 1400);
    this.playTone(233.08, 0.32, 0.15, 'square', 0.82, 1200);
  }

  playTimeout(): void {
    this.playTone(440, 0.16, 0, 'square', 0.8, 1800);
    this.playTone(329.63, 0.3, 0.17, 'square', 0.82, 1600);
  }

  playFinish(): void {
    this.playTone(523.25, 0.15, 0, 'square', 0.78, 2500);
    this.playTone(659.25, 0.15, 0.09, 'square', 0.8, 2600);
    this.playTone(783.99, 0.16, 0.18, 'square', 0.82, 2800);
    this.playTone(1046.5, 0.38, 0.27, 'triangle', 0.9, 3600);
    this.playTone(1318.51, 0.45, 0.36, 'triangle', 0.86, 3800);
  }
}
