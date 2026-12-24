export type OptionCount = 2 | 3;

export interface Question {
  id: string;
  text: string;
  options: string[];
  correctIndex: number;
  optionCount: OptionCount;
}

export interface QuestionBank {
  id: string;
  name: string;
  questions: Question[];
  updatedAt: number;
}

export type GameMode = 'quiz' | 'oaxaca';

export type GamePhase = 'idle' | 'playing' | 'paused' | 'feedback' | 'finished';

export interface GameSettings {
  questionTimeSec: number;
  dwellTimeSec: number;
  soundEnabled: boolean;
}

export interface FeedbackResult {
  selectedIndex: number | null;
  correctIndex: number;
  isCorrect: boolean;
  isTimeout: boolean;
}

export interface GameState {
  phase: GamePhase;
  bankName: string;
  questionIndex: number;
  totalQuestions: number;
  currentQuestion: Question | null;
  score: number;
  correctCount: number;
  timeLeftSec: number;
  questionTimeSec: number;
  activeZone: number | null;
  dwellProgress: number;
  feedback: FeedbackResult | null;
}

export type OaxacaSpeed = 'slow' | 'normal' | 'fast';

export type OaxacaPhase = 'idle' | 'playing' | 'paused' | 'finished';

export interface OaxacaSettings {
  durationSec: number;
  speed: OaxacaSpeed;
}

export type SpriteId =
  | 'aguacate'
  | 'elote'
  | 'calabaza'
  | 'frijol'
  | 'nopal'
  | 'chile'
  | 'cacao'
  | 'chapulin'
  | 'mango'
  | 'quelites'
  | 'refresco'
  | 'frituras'
  | 'dona'
  | 'dulces'
  | 'hamburguesa'
  | 'galletas'
  | 'jugo';

export interface OaxacaItem {
  id: number;
  spriteId: SpriteId;
  label: string;
  isGood: boolean;
  x: number;
  y: number;
  radius: number;
  vy: number;
}

export interface OaxacaFloatingText {
  id: number;
  text: string;
  x: number;
  y: number;
  isGood: boolean;
  age: number;
  maxAge: number;
}

export interface OaxacaParticle {
  x: number;
  y: number;
  vx: number;
  vy: number;
  color: string;
  radius: number;
  age: number;
  maxAge: number;
}

export interface OaxacaPointer {
  slot: number;
  x: number;
  y: number;
}

export interface OaxacaState {
  phase: OaxacaPhase;
  timeLeftSec: number;
  durationSec: number;
  speed: OaxacaSpeed;
  score: number;
  combo: number;
  bestCombo: number;
  hits: number;
  misses: number;
  items: OaxacaItem[];
  floatingTexts: OaxacaFloatingText[];
  particles: OaxacaParticle[];
  pointers: OaxacaPointer[];
}

export type SyncMessage =
  | { type: 'STATE_SYNC'; mode: GameMode; quiz: GameState; oaxaca: OaxacaState }
  | { type: 'REQUEST_STATE' }
  | { type: 'PROJECTOR_READY' }
  | { type: 'projector-heartbeat' }
  | { type: 'projector-disconnect' };

export interface NormalizedPoint {
  x: number;
  y: number;
}

export interface TrackedHand {
  slot: number;
  landmarks: NormalizedPoint[];
  pointer: NormalizedPoint;
}
