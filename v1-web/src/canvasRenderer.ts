import { renderOaxacaScene } from './oaxacaGame';
import type { GameMode, NormalizedPoint, OaxacaState, OptionCount, TrackedHand } from './types';

export const HAND_CONNECTIONS: ReadonlyArray<readonly [number, number]> = [
  [0, 1], [1, 2], [2, 3], [3, 4],
  [0, 5], [5, 6], [6, 7], [7, 8],
  [5, 9], [9, 10], [10, 11], [11, 12],
  [9, 13], [13, 14], [14, 15], [15, 16],
  [13, 17], [0, 17], [17, 18], [18, 19], [19, 20],
];

const ZONE_PALETTE = [
  {
    letter: 'A',
    stroke: '#38bdf8',
    fillIdle: 'rgba(56, 189, 248, 0.08)',
    fillActive: 'rgba(56, 189, 248, 0.2)',
    bar: 'rgba(56, 189, 248, 0.42)',
    badge: '#1a253d',
  },
  {
    letter: 'B',
    stroke: '#f5b82e',
    fillIdle: 'rgba(245, 184, 46, 0.08)',
    fillActive: 'rgba(245, 184, 46, 0.2)',
    bar: 'rgba(245, 184, 46, 0.42)',
    badge: '#1a253d',
  },
  {
    letter: 'C',
    stroke: '#34d399',
    fillIdle: 'rgba(52, 211, 153, 0.08)',
    fillActive: 'rgba(52, 211, 153, 0.2)',
    bar: 'rgba(52, 211, 153, 0.42)',
    badge: '#1a253d',
  },
];

const HAND_PALETTE = [
  {
    skeleton: '#f5b82e',
    tip: '#fde68a',
    reticle: '#f5b82e',
    label: 'M1',
  },
  {
    skeleton: '#38bdf8',
    tip: '#bae6fd',
    reticle: '#38bdf8',
    label: 'M2',
  },
];

export interface CanvasRenderOptions {
  mode: GameMode;
  video: HTMLVideoElement;
  hasCamera: boolean;
  mouseSimulation: boolean;
  optionCount: OptionCount;
  optionLabels: string[];
  activeZone: number | null;
  dwellProgress: number;
  hands: TrackedHand[];
  activeHandSlot: number | null;
  mousePointer: NormalizedPoint | null;
  oaxacaState: OaxacaState;
}

function drawGridBackground(
  ctx: CanvasRenderingContext2D,
  w: number,
  h: number,
  mouseSimulation: boolean,
  mode: GameMode
): void {
  const grad = ctx.createLinearGradient(0, 0, 0, h);
  grad.addColorStop(0, '#0d1424');
  grad.addColorStop(1, '#141d31');
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, w, h);

  ctx.strokeStyle = 'rgba(255, 255, 255, 0.045)';
  ctx.lineWidth = 1;
  const step = 48;
  for (let x = 0; x <= w; x += step) {
    ctx.beginPath();
    ctx.moveTo(x, 0);
    ctx.lineTo(x, h);
    ctx.stroke();
  }
  for (let y = 0; y <= h; y += step) {
    ctx.beginPath();
    ctx.moveTo(0, y);
    ctx.lineTo(w, y);
    ctx.stroke();
  }

  ctx.fillStyle = '#94a3b8';
  ctx.font = '600 15px system-ui, -apple-system, sans-serif';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  const msg = mouseSimulation
    ? mode === 'oaxaca'
      ? 'Modo simulación activo: mueve el cursor para atrapar objetos'
      : 'Modo simulación activo: mueve el cursor sobre una zona'
    : 'Activa la cámara (hasta 2 manos) o el modo simulación con mouse';
  ctx.fillText(msg, w / 2, h / 2);
}

function drawZones(
  ctx: CanvasRenderingContext2D,
  w: number,
  h: number,
  optionCount: OptionCount,
  optionLabels: string[],
  activeZone: number | null,
  dwellProgress: number
): void {
  const zoneWidth = w / optionCount;

  for (let i = 0; i < optionCount; i++) {
    const palette = ZONE_PALETTE[i];
    const x = i * zoneWidth;
    const isActive = activeZone === i;

    ctx.fillStyle = isActive ? palette.fillActive : palette.fillIdle;
    ctx.fillRect(x, 0, zoneWidth, h);

    if (isActive && dwellProgress > 0) {
      const clamped = Math.min(1, Math.max(0, dwellProgress));
      const fillHeight = h * clamped;
      ctx.fillStyle = palette.bar;
      ctx.fillRect(x, h - fillHeight * 0.22, zoneWidth, fillHeight * 0.22);
      ctx.fillStyle = palette.stroke;
      ctx.fillRect(x + 8, h - 12, (zoneWidth - 16) * clamped, 5);
    }

    if (i > 0) {
      ctx.strokeStyle = 'rgba(255, 255, 255, 0.14)';
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      ctx.moveTo(x, 0);
      ctx.lineTo(x, h);
      ctx.stroke();
    }

    if (isActive) {
      ctx.strokeStyle = palette.stroke;
      ctx.lineWidth = 3;
      ctx.strokeRect(x + 1.5, 1.5, zoneWidth - 3, h - 3);
    }

    const badgeSize = 38;
    const badgeX = x + 14;
    const badgeY = 14;
    ctx.fillStyle = isActive ? palette.stroke : palette.badge;
    ctx.strokeStyle = isActive ? palette.stroke : 'rgba(255, 255, 255, 0.16)';
    ctx.lineWidth = 1.5;
    ctx.beginPath();
    ctx.roundRect(badgeX, badgeY, badgeSize, badgeSize, 10);
    ctx.fill();
    ctx.stroke();

    ctx.fillStyle = isActive ? '#0d1424' : '#f1f5f9';
    ctx.font = '800 18px system-ui, -apple-system, sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(palette.letter, badgeX + badgeSize / 2, badgeY + badgeSize / 2 + 0.5);

    const rawLabel = optionLabels[i] ?? `Opción ${palette.letter}`;
    const maxLen = optionCount === 2 ? 24 : 16;
    const label = rawLabel.length > maxLen ? `${rawLabel.slice(0, maxLen - 1)}…` : rawLabel;

    ctx.fillStyle = 'rgba(13, 20, 36, 0.78)';
    ctx.strokeStyle = 'rgba(255, 255, 255, 0.1)';
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.roundRect(badgeX + badgeSize + 10, badgeY + 3, zoneWidth - badgeSize - 36, 32, 9);
    ctx.fill();
    ctx.stroke();

    ctx.fillStyle = '#f1f5f9';
    ctx.font = '600 13px system-ui, -apple-system, sans-serif';
    ctx.textAlign = 'left';
    ctx.textBaseline = 'middle';
    ctx.fillText(label, badgeX + badgeSize + 20, badgeY + 19);
  }
}

function drawHand(ctx: CanvasRenderingContext2D, w: number, h: number, hand: TrackedHand): void {
  const palette = HAND_PALETTE[hand.slot % HAND_PALETTE.length];
  ctx.strokeStyle = palette.skeleton;
  ctx.lineWidth = 2.6;
  ctx.lineCap = 'round';
  for (const [start, end] of HAND_CONNECTIONS) {
    const a = hand.landmarks[start];
    const b = hand.landmarks[end];
    if (!a || !b) continue;
    ctx.beginPath();
    ctx.moveTo(a.x * w, a.y * h);
    ctx.lineTo(b.x * w, b.y * h);
    ctx.stroke();
  }

  for (let i = 0; i < hand.landmarks.length; i++) {
    const lm = hand.landmarks[i];
    const isTip = i === 4 || i === 8 || i === 12 || i === 16 || i === 20;
    ctx.fillStyle = isTip ? palette.tip : '#f1f5f9';
    ctx.beginPath();
    ctx.arc(lm.x * w, lm.y * h, isTip ? 5 : 3.5, 0, Math.PI * 2);
    ctx.fill();
  }
}

function drawPointer(
  ctx: CanvasRenderingContext2D,
  w: number,
  h: number,
  pointer: NormalizedPoint,
  strokeColor: string,
  dwellProgress: number,
  isPrimary: boolean,
  label: string | null
): void {
  const px = pointer.x * w;
  const py = pointer.y * h;
  const radius = isPrimary ? 23 : 17;

  ctx.save();
  ctx.beginPath();
  ctx.arc(px, py, radius, 0, Math.PI * 2);
  ctx.fillStyle = isPrimary ? 'rgba(13, 20, 36, 0.48)' : 'rgba(13, 20, 36, 0.3)';
  ctx.fill();
  ctx.lineWidth = isPrimary ? 2.5 : 2;
  ctx.strokeStyle = isPrimary ? 'rgba(241, 245, 249, 0.45)' : strokeColor;
  ctx.stroke();

  if (isPrimary && dwellProgress > 0) {
    ctx.beginPath();
    ctx.arc(px, py, radius, -Math.PI / 2, -Math.PI / 2 + Math.PI * 2 * Math.min(1, dwellProgress));
    ctx.lineWidth = 4.5;
    ctx.strokeStyle = strokeColor;
    ctx.stroke();
  }

  ctx.beginPath();
  ctx.arc(px, py, isPrimary ? 6.5 : 4.5, 0, Math.PI * 2);
  ctx.fillStyle = strokeColor;
  ctx.fill();

  if (label) {
    ctx.font = '700 11px system-ui, -apple-system, sans-serif';
    ctx.fillStyle = '#f1f5f9';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'bottom';
    ctx.fillText(label, px, py - radius - 5);
  }
  ctx.restore();
}

export function renderTrackerCanvas(ctx: CanvasRenderingContext2D, options: CanvasRenderOptions): void {
  const w = ctx.canvas.width;
  const h = ctx.canvas.height;
  ctx.clearRect(0, 0, w, h);

  if (options.hasCamera && options.video.readyState >= 2) {
    ctx.save();
    ctx.translate(w, 0);
    ctx.scale(-1, 1);
    ctx.drawImage(options.video, 0, 0, w, h);
    ctx.restore();
  } else {
    drawGridBackground(ctx, w, h, options.mouseSimulation, options.mode);
  }

  if (options.mode === 'quiz') {
    drawZones(
      ctx,
      w,
      h,
      options.optionCount,
      options.optionLabels,
      options.activeZone,
      options.dwellProgress
    );

    for (const hand of options.hands) {
      drawHand(ctx, w, h, hand);
      const isPrimary = hand.slot === options.activeHandSlot;
      const palette = HAND_PALETTE[hand.slot % HAND_PALETTE.length];
      const zoneColor =
        isPrimary && options.activeZone !== null && ZONE_PALETTE[options.activeZone]
          ? ZONE_PALETTE[options.activeZone].stroke
          : palette.reticle;
      drawPointer(
        ctx,
        w,
        h,
        hand.pointer,
        zoneColor,
        isPrimary ? options.dwellProgress : 0,
        isPrimary,
        isPrimary ? `${palette.label} ★` : palette.label
      );
    }

    if (!options.hasCamera && options.mouseSimulation && options.mousePointer) {
      const zoneColor =
        options.activeZone !== null && ZONE_PALETTE[options.activeZone]
          ? ZONE_PALETTE[options.activeZone].stroke
          : '#f5b82e';
      drawPointer(ctx, w, h, options.mousePointer, zoneColor, options.dwellProgress, true, null);
    }
    return;
  }

  renderOaxacaScene(ctx, options.oaxacaState, { drawBackground: false, drawPointers: false });

  for (const hand of options.hands) {
    drawHand(ctx, w, h, hand);
    const palette = HAND_PALETTE[hand.slot % HAND_PALETTE.length];
    drawPointer(ctx, w, h, hand.pointer, palette.reticle, 0, true, palette.label);
  }

  if (!options.hasCamera && options.mouseSimulation && options.mousePointer) {
    drawPointer(ctx, w, h, options.mousePointer, '#f5b82e', 0, true, 'M1');
  }
}
