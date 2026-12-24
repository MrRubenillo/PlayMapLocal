import { createDefaultBank } from './defaultBank';
import type { GameSettings, OaxacaSettings, OaxacaSpeed, OptionCount, Question, QuestionBank } from './types';

const BANKS_KEY = 'playmap_local_banks_v1';
const ACTIVE_BANK_KEY = 'playmap_local_active_bank_v1';
const SETTINGS_KEY = 'playmap_local_settings_v1';
const OAXACA_SETTINGS_KEY = 'playmap_local_oaxaca_settings_v1';

const DEFAULT_SETTINGS: GameSettings = {
  questionTimeSec: 15,
  dwellTimeSec: 1.5,
  soundEnabled: true,
};

const DEFAULT_OAXACA_SETTINGS: OaxacaSettings = {
  durationSec: 60,
  speed: 'normal',
};

export function generateId(prefix = 'id'): string {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return `${prefix}-${crypto.randomUUID().slice(0, 8)}`;
  }
  return `${prefix}-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 7)}`;
}

function sanitizeQuestion(raw: unknown): Question | null {
  if (!raw || typeof raw !== 'object') {
    return null;
  }
  const obj = raw as Record<string, unknown>;
  const text = typeof obj.text === 'string' ? obj.text.trim() : '';
  const rawOptions = Array.isArray(obj.options)
    ? obj.options.filter((item): item is string => typeof item === 'string' && item.trim().length > 0).map((s) => s.trim())
    : [];
  if (!text || rawOptions.length < 2) {
    return null;
  }
  const optionCount: OptionCount = rawOptions.length === 2 || obj.optionCount === 2 ? 2 : 3;
  const options = rawOptions.slice(0, optionCount);
  if (options.length < 2) {
    return null;
  }
  const rawIndex = typeof obj.correctIndex === 'number' ? Math.trunc(obj.correctIndex) : 0;
  const correctIndex = rawIndex >= 0 && rawIndex < options.length ? rawIndex : 0;
  return {
    id: typeof obj.id === 'string' && obj.id.trim() ? obj.id : generateId('q'),
    text,
    options,
    correctIndex,
    optionCount: options.length === 2 ? 2 : 3,
  };
}

function sanitizeBank(raw: unknown): QuestionBank | null {
  if (!raw || typeof raw !== 'object') {
    return null;
  }
  const obj = raw as Record<string, unknown>;
  const name = typeof obj.name === 'string' && obj.name.trim() ? obj.name.trim() : 'Banco sin nombre';
  const questions = Array.isArray(obj.questions)
    ? obj.questions.map(sanitizeQuestion).filter((q): q is Question => q !== null)
    : [];
  return {
    id: typeof obj.id === 'string' && obj.id.trim() ? obj.id : generateId('bank'),
    name,
    questions,
    updatedAt: typeof obj.updatedAt === 'number' ? obj.updatedAt : Date.now(),
  };
}

export function loadBanks(): QuestionBank[] {
  try {
    const raw = localStorage.getItem(BANKS_KEY);
    if (!raw) {
      const seed = [createDefaultBank()];
      saveBanks(seed);
      return seed;
    }
    const parsed = JSON.parse(raw);
    if (!Array.isArray(parsed)) {
      const seed = [createDefaultBank()];
      saveBanks(seed);
      return seed;
    }
    const banks = parsed.map(sanitizeBank).filter((b): b is QuestionBank => b !== null);
    if (banks.length === 0) {
      const seed = [createDefaultBank()];
      saveBanks(seed);
      return seed;
    }
    return banks;
  } catch {
    const seed = [createDefaultBank()];
    saveBanks(seed);
    return seed;
  }
}

export function saveBanks(banks: QuestionBank[]): void {
  try {
    localStorage.setItem(BANKS_KEY, JSON.stringify(banks));
  } catch {
    return;
  }
}

export function loadActiveBankId(banks: QuestionBank[]): string {
  try {
    const stored = localStorage.getItem(ACTIVE_BANK_KEY);
    if (stored && banks.some((b) => b.id === stored)) {
      return stored;
    }
  } catch {
    return banks[0].id;
  }
  return banks[0].id;
}

export function saveActiveBankId(bankId: string): void {
  try {
    localStorage.setItem(ACTIVE_BANK_KEY, bankId);
  } catch {
    return;
  }
}

export function loadSettings(): GameSettings {
  try {
    const raw = localStorage.getItem(SETTINGS_KEY);
    if (!raw) {
      return { ...DEFAULT_SETTINGS };
    }
    const parsed = JSON.parse(raw) as Partial<GameSettings>;
    const questionTimeSec =
      typeof parsed.questionTimeSec === 'number' && parsed.questionTimeSec >= 5 && parsed.questionTimeSec <= 120
        ? Math.round(parsed.questionTimeSec)
        : DEFAULT_SETTINGS.questionTimeSec;
    const dwellTimeSec =
      typeof parsed.dwellTimeSec === 'number' && parsed.dwellTimeSec >= 0.4 && parsed.dwellTimeSec <= 5
        ? Math.round(parsed.dwellTimeSec * 10) / 10
        : DEFAULT_SETTINGS.dwellTimeSec;
    const soundEnabled = typeof parsed.soundEnabled === 'boolean' ? parsed.soundEnabled : DEFAULT_SETTINGS.soundEnabled;
    return { questionTimeSec, dwellTimeSec, soundEnabled };
  } catch {
    return { ...DEFAULT_SETTINGS };
  }
}

export function saveSettings(settings: GameSettings): void {
  try {
    localStorage.setItem(SETTINGS_KEY, JSON.stringify(settings));
  } catch {
    return;
  }
}

export function loadOaxacaSettings(): OaxacaSettings {
  try {
    const raw = localStorage.getItem(OAXACA_SETTINGS_KEY);
    if (!raw) {
      return { ...DEFAULT_OAXACA_SETTINGS };
    }
    const parsed = JSON.parse(raw) as Partial<OaxacaSettings>;
    const durationSec =
      typeof parsed.durationSec === 'number' && parsed.durationSec >= 15 && parsed.durationSec <= 180
        ? Math.round(parsed.durationSec)
        : DEFAULT_OAXACA_SETTINGS.durationSec;
    const validSpeeds: OaxacaSpeed[] = ['slow', 'normal', 'fast'];
    const speed: OaxacaSpeed =
      parsed.speed && validSpeeds.includes(parsed.speed) ? parsed.speed : DEFAULT_OAXACA_SETTINGS.speed;
    return { durationSec, speed };
  } catch {
    return { ...DEFAULT_OAXACA_SETTINGS };
  }
}

export function saveOaxacaSettings(settings: OaxacaSettings): void {
  try {
    localStorage.setItem(OAXACA_SETTINGS_KEY, JSON.stringify(settings));
  } catch {
    return;
  }
}
