import { FilesetResolver, HandLandmarker } from '@mediapipe/tasks-vision';
import type { NormalizedPoint, TrackedHand } from './types';

interface RawHandCandidate {
  landmarks: NormalizedPoint[];
  rawPointer: NormalizedPoint;
}

export class HandTracker {
  private landmarker: HandLandmarker | null = null;
  private stream: MediaStream | null = null;
  private lastVideoTime = -1;
  private lastTimestampMs = 0;
  private initPromise: Promise<void> | null = null;
  private lastResult: TrackedHand[] = [];
  private smoothedPointers: [NormalizedPoint | null, NormalizedPoint | null] = [null, null];
  private readonly emaAlpha = 0.35;

  get isReady(): boolean {
    return this.landmarker !== null;
  }

  get isCameraActive(): boolean {
    return this.stream !== null;
  }

  getLastResult(): TrackedHand[] {
    return this.lastResult;
  }

  async init(): Promise<void> {
    if (this.landmarker) {
      return;
    }
    if (this.initPromise) {
      return this.initPromise;
    }
    this.initPromise = this.loadModel();
    try {
      await this.initPromise;
    } finally {
      this.initPromise = null;
    }
  }

  private async loadModel(): Promise<void> {
    const base = import.meta.env.BASE_URL;
    const wasmPath = `${base}mediapipe/wasm`;
    const modelPath = `${base}mediapipe/hand_landmarker.task`;
    const vision = await FilesetResolver.forVisionTasks(wasmPath);
    try {
      this.landmarker = await HandLandmarker.createFromOptions(vision, {
        baseOptions: {
          modelAssetPath: modelPath,
          delegate: 'GPU',
        },
        runningMode: 'VIDEO',
        numHands: 2,
        minHandDetectionConfidence: 0.5,
        minHandPresenceConfidence: 0.5,
        minTrackingConfidence: 0.5,
      });
    } catch {
      this.landmarker = await HandLandmarker.createFromOptions(vision, {
        baseOptions: {
          modelAssetPath: modelPath,
          delegate: 'CPU',
        },
        runningMode: 'VIDEO',
        numHands: 2,
        minHandDetectionConfidence: 0.5,
        minHandPresenceConfidence: 0.5,
        minTrackingConfidence: 0.5,
      });
    }
  }

  async startCamera(videoEl: HTMLVideoElement): Promise<void> {
    if (this.stream) {
      return;
    }
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      throw new Error('Este navegador no soporta acceso a cámara web.');
    }
    const stream = await navigator.mediaDevices.getUserMedia({
      video: {
        width: { ideal: 1280 },
        height: { ideal: 720 },
        facingMode: 'user',
      },
      audio: false,
    });
    this.stream = stream;
    videoEl.srcObject = stream;
    await new Promise<void>((resolve, reject) => {
      const onLoaded = () => {
        videoEl.removeEventListener('loadedmetadata', onLoaded);
        videoEl.removeEventListener('error', onError);
        resolve();
      };
      const onError = () => {
        videoEl.removeEventListener('loadedmetadata', onLoaded);
        videoEl.removeEventListener('error', onError);
        reject(new Error('No se pudo inicializar el flujo de video.'));
      };
      videoEl.addEventListener('loadedmetadata', onLoaded);
      videoEl.addEventListener('error', onError);
    });
    await videoEl.play();
    this.lastVideoTime = -1;
    this.lastResult = [];
    this.smoothedPointers = [null, null];
  }

  stopCamera(videoEl: HTMLVideoElement): void {
    if (this.stream) {
      for (const track of this.stream.getTracks()) {
        track.stop();
      }
      this.stream = null;
    }
    videoEl.pause();
    videoEl.srcObject = null;
    this.lastVideoTime = -1;
    this.lastResult = [];
    this.smoothedPointers = [null, null];
  }

  private distanceSq(a: NormalizedPoint, b: NormalizedPoint): number {
    const dx = a.x - b.x;
    const dy = a.y - b.y;
    return dx * dx + dy * dy;
  }

  private assignSlots(candidates: RawHandCandidate[]): Array<{ slot: number; candidate: RawHandCandidate }> {
    const prev0 = this.smoothedPointers[0];
    const prev1 = this.smoothedPointers[1];

    if (candidates.length === 1) {
      const c = candidates[0];
      if (prev0 && prev1) {
        const slot = this.distanceSq(c.rawPointer, prev0) <= this.distanceSq(c.rawPointer, prev1) ? 0 : 1;
        return [{ slot, candidate: c }];
      }
      if (prev1 && !prev0) {
        return [{ slot: 1, candidate: c }];
      }
      return [{ slot: 0, candidate: c }];
    }

    const c0 = candidates[0];
    const c1 = candidates[1];

    if (prev0 && prev1) {
      const directCost = this.distanceSq(c0.rawPointer, prev0) + this.distanceSq(c1.rawPointer, prev1);
      const swappedCost = this.distanceSq(c0.rawPointer, prev1) + this.distanceSq(c1.rawPointer, prev0);
      if (swappedCost < directCost) {
        return [
          { slot: 0, candidate: c1 },
          { slot: 1, candidate: c0 },
        ];
      }
      return [
        { slot: 0, candidate: c0 },
        { slot: 1, candidate: c1 },
      ];
    }

    if (prev0 && !prev1) {
      if (this.distanceSq(c1.rawPointer, prev0) < this.distanceSq(c0.rawPointer, prev0)) {
        return [
          { slot: 0, candidate: c1 },
          { slot: 1, candidate: c0 },
        ];
      }
      return [
        { slot: 0, candidate: c0 },
        { slot: 1, candidate: c1 },
      ];
    }

    if (prev1 && !prev0) {
      if (this.distanceSq(c0.rawPointer, prev1) < this.distanceSq(c1.rawPointer, prev1)) {
        return [
          { slot: 0, candidate: c1 },
          { slot: 1, candidate: c0 },
        ];
      }
      return [
        { slot: 0, candidate: c0 },
        { slot: 1, candidate: c1 },
      ];
    }

    if (c0.rawPointer.x <= c1.rawPointer.x) {
      return [
        { slot: 0, candidate: c0 },
        { slot: 1, candidate: c1 },
      ];
    }
    return [
      { slot: 0, candidate: c1 },
      { slot: 1, candidate: c0 },
    ];
  }

  detect(videoEl: HTMLVideoElement, timestampMs: number): TrackedHand[] {
    if (!this.landmarker || !this.stream || videoEl.readyState < 2) {
      this.lastResult = [];
      this.smoothedPointers = [null, null];
      return [];
    }
    if (videoEl.currentTime === this.lastVideoTime) {
      return this.lastResult;
    }
    this.lastVideoTime = videoEl.currentTime;
    const safeTimestampMs = timestampMs > this.lastTimestampMs ? timestampMs : this.lastTimestampMs + 1;
    this.lastTimestampMs = safeTimestampMs;
    const result = this.landmarker.detectForVideo(videoEl, safeTimestampMs);
    if (!result.landmarks || result.landmarks.length === 0) {
      this.lastResult = [];
      this.smoothedPointers = [null, null];
      return [];
    }

    const palmIndices = [0, 5, 9, 17];
    const candidates: RawHandCandidate[] = result.landmarks.slice(0, 2).map((rawHand) => {
      const landmarks: NormalizedPoint[] = rawHand.map((lm) => ({
        x: 1 - lm.x,
        y: lm.y,
      }));
      let sumX = 0;
      let sumY = 0;
      for (const idx of palmIndices) {
        sumX += landmarks[idx].x;
        sumY += landmarks[idx].y;
      }
      return {
        landmarks,
        rawPointer: {
          x: Math.max(0, Math.min(1, sumX / palmIndices.length)),
          y: Math.max(0, Math.min(1, sumY / palmIndices.length)),
        },
      };
    });

    const assigned = this.assignSlots(candidates);
    const usedSlots = new Set<number>();
    const tracked: TrackedHand[] = [];

    for (const entry of assigned) {
      const slot = entry.slot;
      usedSlots.add(slot);
      const raw = entry.candidate.rawPointer;
      const prev = this.smoothedPointers[slot];
      const smoothed: NormalizedPoint = prev
        ? {
            x: prev.x + this.emaAlpha * (raw.x - prev.x),
            y: prev.y + this.emaAlpha * (raw.y - prev.y),
          }
        : { x: raw.x, y: raw.y };
      this.smoothedPointers[slot] = smoothed;
      tracked.push({
        slot,
        landmarks: entry.candidate.landmarks,
        pointer: { x: smoothed.x, y: smoothed.y },
      });
    }

    if (!usedSlots.has(0)) {
      this.smoothedPointers[0] = null;
    }
    if (!usedSlots.has(1)) {
      this.smoothedPointers[1] = null;
    }

    tracked.sort((a, b) => a.slot - b.slot);
    this.lastResult = tracked;
    return this.lastResult;
  }
}
