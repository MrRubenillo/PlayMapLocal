import { getSpriteImage } from './sprites';
import type {
  OaxacaFloatingText,
  OaxacaItem,
  OaxacaParticle,
  OaxacaPhase,
  OaxacaPointer,
  OaxacaSettings,
  OaxacaSpeed,
  OaxacaState,
  SpriteId,
} from './types';

export interface OaxacaCatalogEntry {
  spriteId: SpriteId;
  label: string;
  isGood: boolean;
}

export const OAXACA_GOOD_ITEMS: ReadonlyArray<OaxacaCatalogEntry> = [
  { spriteId: 'aguacate', label: 'Aguacate', isGood: true },
  { spriteId: 'elote', label: 'Elote', isGood: true },
  { spriteId: 'calabaza', label: 'Calabaza', isGood: true },
  { spriteId: 'frijol', label: 'Frijol', isGood: true },
  { spriteId: 'nopal', label: 'Nopal', isGood: true },
  { spriteId: 'chile', label: 'Chile', isGood: true },
  { spriteId: 'cacao', label: 'Cacao', isGood: true },
  { spriteId: 'chapulin', label: 'Chapulín', isGood: true },
  { spriteId: 'mango', label: 'Mango', isGood: true },
  { spriteId: 'quelites', label: 'Quelites', isGood: true },
];

export const OAXACA_BAD_ITEMS: ReadonlyArray<OaxacaCatalogEntry> = [
  { spriteId: 'refresco', label: 'Refresco', isGood: false },
  { spriteId: 'frituras', label: 'Frituras', isGood: false },
  { spriteId: 'dona', label: 'Dona', isGood: false },
  { spriteId: 'dulces', label: 'Dulces', isGood: false },
  { spriteId: 'hamburguesa', label: 'Hamburguesa', isGood: false },
  { spriteId: 'galletas', label: 'Galletas', isGood: false },
  { spriteId: 'jugo', label: 'Jugo azucarado', isGood: false },
];

const SPEED_CONFIG: Record<OaxacaSpeed, { baseVy: number; spawnIntervalSec: number }> = {
  slow: { baseVy: 0.16, spawnIntervalSec: 1.15 },
  normal: { baseVy: 0.24, spawnIntervalSec: 0.85 },
  fast: { baseVy: 0.34, spawnIntervalSec: 0.62 },
};

const HAND_POINTER_COLORS = ['#f5b82e', '#38bdf8'];
const HAND_POINTER_ACCENTS = ['#fde68a', '#bae6fd'];

export interface OaxacaCallbacks {
  onGoodCatch: () => void;
  onBadCatch: () => void;
  onFinish: () => void;
}

export class OaxacaGameEngine {
  private phase: OaxacaPhase = 'idle';
  private durationSec: number;
  private timeLeftSec: number;
  private speed: OaxacaSpeed;
  private score = 0;
  private combo = 0;
  private bestCombo = 0;
  private hits = 0;
  private misses = 0;
  private items: OaxacaItem[] = [];
  private floatingTexts: OaxacaFloatingText[] = [];
  private particles: OaxacaParticle[] = [];
  private pointers: OaxacaPointer[] = [];
  private spawnTimer = 0;
  private nextId = 1;
  private callbacks: OaxacaCallbacks;

  constructor(settings: OaxacaSettings, callbacks: OaxacaCallbacks) {
    this.durationSec = settings.durationSec;
    this.timeLeftSec = settings.durationSec;
    this.speed = settings.speed;
    this.callbacks = callbacks;
  }

  getPhase(): OaxacaPhase {
    return this.phase;
  }

  getState(): OaxacaState {
    return {
      phase: this.phase,
      timeLeftSec: Math.max(0, this.timeLeftSec),
      durationSec: this.durationSec,
      speed: this.speed,
      score: this.score,
      combo: this.combo,
      bestCombo: this.bestCombo,
      hits: this.hits,
      misses: this.misses,
      items: this.items.map((item) => ({ ...item })),
      floatingTexts: this.floatingTexts.map((ft) => ({ ...ft })),
      particles: this.particles.map((p) => ({ ...p })),
      pointers: this.pointers.map((ptr) => ({ ...ptr })),
    };
  }

  updateSettings(settings: OaxacaSettings): void {
    this.durationSec = settings.durationSec;
    this.speed = settings.speed;
    if (this.phase === 'idle') {
      this.timeLeftSec = settings.durationSec;
    }
  }

  start(): void {
    this.phase = 'playing';
    this.timeLeftSec = this.durationSec;
    this.score = 0;
    this.combo = 0;
    this.bestCombo = 0;
    this.hits = 0;
    this.misses = 0;
    this.items = [];
    this.floatingTexts = [];
    this.particles = [];
    this.spawnTimer = 0.25;
  }

  pause(): void {
    if (this.phase === 'playing') {
      this.phase = 'paused';
    }
  }

  togglePause(): void {
    if (this.phase === 'playing') {
      this.phase = 'paused';
    } else if (this.phase === 'paused') {
      this.phase = 'playing';
    }
  }

  reset(): void {
    this.phase = 'idle';
    this.timeLeftSec = this.durationSec;
    this.score = 0;
    this.combo = 0;
    this.bestCombo = 0;
    this.hits = 0;
    this.misses = 0;
    this.items = [];
    this.floatingTexts = [];
    this.particles = [];
    this.spawnTimer = 0;
  }

  private spawnItem(speedMult: number): void {
    const isGood = Math.random() < 0.65;
    const pool = isGood ? OAXACA_GOOD_ITEMS : OAXACA_BAD_ITEMS;
    const entry = pool[Math.floor(Math.random() * pool.length)];
    const cfg = SPEED_CONFIG[this.speed];
    const variance = 0.88 + Math.random() * 0.28;
    this.items.push({
      id: this.nextId++,
      spriteId: entry.spriteId,
      label: entry.label,
      isGood,
      x: 0.1 + Math.random() * 0.8,
      y: -0.05,
      radius: 0.052,
      vy: cfg.baseVy * speedMult * variance,
    });
  }

  private spawnFeedbackBurst(x: number, y: number, isGood: boolean): void {
    this.floatingTexts.push({
      id: this.nextId++,
      text: isGood ? '+10' : '-10',
      x,
      y,
      isGood,
      age: 0,
      maxAge: 0.85,
    });

    const palette = isGood ? ['#10b981', '#34d399', '#f5b82e', '#fde68a'] : ['#f43f5e', '#fb7185', '#fca5a5', '#e11d48'];
    const count = 12;
    for (let i = 0; i < count; i++) {
      const angle = (Math.PI * 2 * i) / count + (Math.random() - 0.5) * 0.35;
      const spd = 0.12 + Math.random() * 0.2;
      this.particles.push({
        x,
        y,
        vx: Math.cos(angle) * spd,
        vy: Math.sin(angle) * spd - 0.06,
        color: palette[i % palette.length],
        radius: 0.008 + Math.random() * 0.006,
        age: 0,
        maxAge: 0.6,
      });
    }
  }

  step(dt: number, pointers: OaxacaPointer[]): boolean {
    this.pointers = pointers.map((ptr) => ({ slot: ptr.slot, x: ptr.x, y: ptr.y }));
    const prevPhase = this.phase;

    if (this.phase !== 'playing') {
      return false;
    }

    this.timeLeftSec -= dt;
    if (this.timeLeftSec <= 0) {
      this.timeLeftSec = 0;
      this.phase = 'finished';
      this.items = [];
      this.callbacks.onFinish();
      return prevPhase !== this.phase;
    }

    const elapsed = this.durationSec - this.timeLeftSec;
    const progress = this.durationSec > 0 ? Math.min(1, Math.max(0, elapsed / this.durationSec)) : 0;
    const speedMult = 1 + 0.45 * progress;
    const intervalMult = 1 - 0.28 * progress;
    const cfg = SPEED_CONFIG[this.speed];

    this.spawnTimer -= dt;
    if (this.spawnTimer <= 0) {
      this.spawnItem(speedMult);
      this.spawnTimer = cfg.spawnIntervalSec * intervalMult;
    }

    const aspect = 16 / 9;
    const survivingItems: OaxacaItem[] = [];
    for (const item of this.items) {
      item.y += item.vy * dt;
      if (item.y > 1.15) {
        continue;
      }

      let caught = false;
      for (const ptr of pointers) {
        const dx = (item.x - ptr.x) * aspect;
        const dy = item.y - ptr.y;
        const hitDist = item.radius + 0.05;
        if (dx * dx + dy * dy <= hitDist * hitDist) {
          caught = true;
          break;
        }
      }

      if (caught) {
        if (item.isGood) {
          this.score += 10;
          this.hits += 1;
          this.combo += 1;
          if (this.combo > this.bestCombo) {
            this.bestCombo = this.combo;
          }
          this.spawnFeedbackBurst(item.x, item.y, true);
          this.callbacks.onGoodCatch();
        } else {
          this.score -= 10;
          this.misses += 1;
          this.combo = 0;
          this.spawnFeedbackBurst(item.x, item.y, false);
          this.callbacks.onBadCatch();
        }
      } else {
        survivingItems.push(item);
      }
    }
    this.items = survivingItems;

    const nextTexts: OaxacaFloatingText[] = [];
    for (const ft of this.floatingTexts) {
      ft.age += dt;
      ft.y -= 0.14 * dt;
      if (ft.age < ft.maxAge) {
        nextTexts.push(ft);
      }
    }
    this.floatingTexts = nextTexts;

    const nextParticles: OaxacaParticle[] = [];
    for (const p of this.particles) {
      p.age += dt;
      p.x += p.vx * dt;
      p.y += p.vy * dt;
      p.vy += 0.48 * dt;
      if (p.age < p.maxAge) {
        nextParticles.push(p);
      }
    }
    this.particles = nextParticles;

    return false;
  }
}

export interface OaxacaRenderOptions {
  drawBackground: boolean;
  drawPointers: boolean;
  safeTopPx?: number;
  safeBottomPx?: number;
  safeSidePx?: number;
}

interface PlayBounds {
  x: number;
  y: number;
  w: number;
  h: number;
  unit: number;
}

function computePlayBounds(w: number, h: number, options: OaxacaRenderOptions): PlayBounds {
  const safeTop = options.safeTopPx ?? 0;
  const safeBottom = options.safeBottomPx ?? 0;
  const safeSide = options.safeSidePx ?? 0;
  const availW = Math.max(1, w - safeSide * 2);
  const availH = Math.max(1, h - safeTop - safeBottom);
  const unit = Math.min(availW / (16 / 9), availH);
  return {
    x: safeSide,
    y: safeTop,
    w: availW,
    h: availH,
    unit,
  };
}

function drawOaxacaBackground(ctx: CanvasRenderingContext2D, w: number, h: number): void {
  const sky = ctx.createLinearGradient(0, 0, 0, h);
  sky.addColorStop(0, '#0a1614');
  sky.addColorStop(0.55, '#0f231e');
  sky.addColorStop(1, '#0d1424');
  ctx.fillStyle = sky;
  ctx.fillRect(0, 0, w, h);

  const warmGlow = ctx.createRadialGradient(w * 0.5, h * 0.12, 20, w * 0.5, h * 0.12, w * 0.55);
  warmGlow.addColorStop(0, 'rgba(245, 184, 46, 0.08)');
  warmGlow.addColorStop(1, 'rgba(245, 184, 46, 0)');
  ctx.fillStyle = warmGlow;
  ctx.fillRect(0, 0, w, h);

  const forestGlow = ctx.createRadialGradient(w * 0.2, h * 0.85, 20, w * 0.2, h * 0.85, w * 0.5);
  forestGlow.addColorStop(0, 'rgba(16, 185, 129, 0.12)');
  forestGlow.addColorStop(1, 'rgba(16, 185, 129, 0)');
  ctx.fillStyle = forestGlow;
  ctx.fillRect(0, 0, w, h);

  ctx.strokeStyle = 'rgba(255, 255, 255, 0.035)';
  ctx.lineWidth = 1;
  const step = Math.round(h / 10);
  for (let y = step; y < h; y += step) {
    ctx.beginPath();
    ctx.moveTo(0, y);
    ctx.lineTo(w, y);
    ctx.stroke();
  }

  ctx.fillStyle = 'rgba(10, 22, 19, 0.65)';
  ctx.beginPath();
  ctx.moveTo(0, h);
  ctx.quadraticCurveTo(w * 0.2, h * 0.83, w * 0.45, h * 0.91);
  ctx.quadraticCurveTo(w * 0.72, h * 0.8, w, h * 0.9);
  ctx.lineTo(w, h);
  ctx.closePath();
  ctx.fill();

  ctx.fillStyle = 'rgba(13, 20, 36, 0.7)';
  ctx.beginPath();
  ctx.moveTo(0, h);
  ctx.quadraticCurveTo(w * 0.34, h * 0.9, w * 0.62, h * 0.95);
  ctx.quadraticCurveTo(w * 0.86, h * 0.87, w, h * 0.96);
  ctx.lineTo(w, h);
  ctx.closePath();
  ctx.fill();
}

function drawOaxacaItem(
  ctx: CanvasRenderingContext2D,
  bounds: PlayBounds,
  canvasW: number,
  item: OaxacaItem
): void {
  const px = bounds.x + item.x * bounds.w;
  const py = bounds.y + item.y * bounds.h;
  const r = item.radius * bounds.unit;

  ctx.save();
  ctx.shadowColor = item.isGood ? 'rgba(16, 185, 129, 0.28)' : 'rgba(244, 63, 94, 0.28)';
  ctx.shadowBlur = 14;

  ctx.beginPath();
  ctx.arc(px, py, r, 0, Math.PI * 2);
  ctx.fillStyle = '#141d31';
  ctx.fill();

  ctx.lineWidth = Math.max(2.5, r * 0.085);
  ctx.strokeStyle = item.isGood ? '#10b981' : '#f43f5e';
  ctx.stroke();

  if (item.isGood) {
    ctx.beginPath();
    ctx.arc(px, py, r * 0.88, 0, Math.PI * 2);
    ctx.lineWidth = Math.max(1, r * 0.03);
    ctx.strokeStyle = 'rgba(245, 184, 46, 0.55)';
    ctx.stroke();
  }

  ctx.shadowBlur = 0;

  const sprite = getSpriteImage(item.spriteId);
  if (sprite) {
    const size = r * 1.48;
    ctx.drawImage(sprite, px - size / 2, py - size / 2, size, size);
  } else {
    ctx.fillStyle = item.isGood ? '#34d399' : '#fb7185';
    ctx.beginPath();
    ctx.arc(px, py, r * 0.42, 0, Math.PI * 2);
    ctx.fill();
  }

  const fontSize = Math.max(11, Math.round(r * 0.31));
  ctx.font = `700 ${fontSize}px system-ui, -apple-system, sans-serif`;
  const textWidth = ctx.measureText(item.label).width;
  const pillW = textWidth + 16;
  const pillH = fontSize + 10;
  const pillX = Math.max(pillW / 2 + 8, Math.min(canvasW - pillW / 2 - 8, px));
  const pillY = py + r - pillH * 0.22;

  ctx.fillStyle = '#0d1424';
  ctx.strokeStyle = item.isGood ? 'rgba(16, 185, 129, 0.55)' : 'rgba(244, 63, 94, 0.55)';
  ctx.lineWidth = 1.25;
  ctx.beginPath();
  ctx.roundRect(pillX - pillW / 2, pillY, pillW, pillH, pillH / 2);
  ctx.fill();
  ctx.stroke();

  ctx.fillStyle = '#f1f5f9';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText(item.label, pillX, pillY + pillH / 2 + 0.5);
  ctx.restore();
}

function drawOaxacaPointer(ctx: CanvasRenderingContext2D, bounds: PlayBounds, ptr: OaxacaPointer): void {
  const px = bounds.x + ptr.x * bounds.w;
  const py = bounds.y + ptr.y * bounds.h;
  const color = HAND_POINTER_COLORS[ptr.slot % HAND_POINTER_COLORS.length];
  const accent = HAND_POINTER_ACCENTS[ptr.slot % HAND_POINTER_ACCENTS.length];
  const r = Math.max(22, bounds.unit * 0.044);

  ctx.save();
  ctx.shadowColor = color;
  ctx.shadowBlur = 16;

  ctx.beginPath();
  ctx.arc(px, py, r, 0, Math.PI * 2);
  ctx.fillStyle = 'rgba(13, 20, 36, 0.36)';
  ctx.fill();
  ctx.lineWidth = 3.5;
  ctx.strokeStyle = color;
  ctx.stroke();

  ctx.beginPath();
  ctx.arc(px, py, r * 0.28, 0, Math.PI * 2);
  ctx.fillStyle = accent;
  ctx.fill();

  ctx.shadowBlur = 0;
  ctx.font = `700 ${Math.max(11, Math.round(r * 0.4))}px system-ui, -apple-system, sans-serif`;
  ctx.fillStyle = '#f1f5f9';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'bottom';
  ctx.fillText(`M${ptr.slot + 1}`, px, Math.max(14, py - r - 6));
  ctx.restore();
}

export function renderOaxacaScene(
  ctx: CanvasRenderingContext2D,
  state: OaxacaState,
  options: OaxacaRenderOptions
): void {
  const w = ctx.canvas.width;
  const h = ctx.canvas.height;
  const bounds = computePlayBounds(w, h, options);

  if (options.drawBackground) {
    drawOaxacaBackground(ctx, w, h);
  }

  for (const item of state.items) {
    drawOaxacaItem(ctx, bounds, w, item);
  }

  for (const p of state.particles) {
    const alpha = Math.max(0, 1 - p.age / p.maxAge);
    ctx.save();
    ctx.globalAlpha = alpha;
    ctx.fillStyle = p.color;
    ctx.beginPath();
    ctx.arc(
      bounds.x + p.x * bounds.w,
      bounds.y + p.y * bounds.h,
      Math.max(2, p.radius * bounds.unit * alpha),
      0,
      Math.PI * 2
    );
    ctx.fill();
    ctx.restore();
  }

  for (const ft of state.floatingTexts) {
    const alpha = Math.max(0, 1 - ft.age / ft.maxAge);
    const scale = 1 + 0.3 * (1 - alpha);
    const fontSize = Math.round(Math.max(22, bounds.unit * 0.046) * scale);
    ctx.save();
    ctx.globalAlpha = alpha;
    ctx.font = `800 ${fontSize}px system-ui, -apple-system, sans-serif`;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.lineWidth = 4;
    ctx.strokeStyle = 'rgba(13, 20, 36, 0.9)';
    const tx = bounds.x + ft.x * bounds.w;
    const ty = bounds.y + ft.y * bounds.h;
    ctx.strokeText(ft.text, tx, ty);
    ctx.fillStyle = ft.isGood ? '#34d399' : '#fb7185';
    ctx.fillText(ft.text, tx, ty);
    ctx.restore();
  }

  if (options.drawPointers) {
    for (const ptr of state.pointers) {
      drawOaxacaPointer(ctx, bounds, ptr);
    }
  }
}
