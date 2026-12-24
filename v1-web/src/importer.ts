import { generateId } from './storage';
import type { OptionCount, Question } from './types';

function normalizeText(value: string): string {
  return value
    .trim()
    .toLowerCase()
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '');
}

function resolveCorrectIndex(rawCorrect: unknown, options: string[]): number {
  if (typeof rawCorrect === 'number' && Number.isFinite(rawCorrect)) {
    const idx = Math.trunc(rawCorrect);
    if (idx >= 0 && idx < options.length) {
      return idx;
    }
    if (idx >= 1 && idx <= options.length) {
      return idx - 1;
    }
  }
  if (typeof rawCorrect === 'boolean') {
    return rawCorrect ? 0 : 1;
  }
  if (typeof rawCorrect === 'string') {
    const cleaned = normalizeText(rawCorrect);
    if (cleaned === 'a' || cleaned === '0' || cleaned === '1' || cleaned === 'opcion a') {
      return 0;
    }
    if (cleaned === 'b' || cleaned === '2' || cleaned === 'opcion b') {
      return 1;
    }
    if ((cleaned === 'c' || cleaned === '3' || cleaned === 'opcion c') && options.length >= 3) {
      return 2;
    }
    if (cleaned === 'si' || cleaned === 'yes' || cleaned === 'true' || cleaned === 'verdadero') {
      const yesIdx = options.findIndex((opt) => normalizeText(opt) === 'si');
      return yesIdx >= 0 ? yesIdx : 0;
    }
    if (cleaned === 'no' || cleaned === 'false' || cleaned === 'falso') {
      const noIdx = options.findIndex((opt) => normalizeText(opt) === 'no');
      return noIdx >= 0 ? noIdx : Math.min(1, options.length - 1);
    }
    const matched = options.findIndex((opt) => normalizeText(opt) === cleaned);
    if (matched >= 0) {
      return matched;
    }
  }
  return 0;
}

function buildQuestion(text: string, rawOptions: string[], rawCorrect: unknown): Question | null {
  const cleanText = text.trim();
  const options = rawOptions.map((o) => o.trim()).filter((o) => o.length > 0 && o !== '-');
  if (!cleanText || options.length < 2) {
    return null;
  }
  const optionCount: OptionCount = options.length === 2 ? 2 : 3;
  const trimmedOptions = options.slice(0, optionCount);
  const correctIndex = resolveCorrectIndex(rawCorrect, trimmedOptions);
  return {
    id: generateId('q'),
    text: cleanText,
    options: trimmedOptions,
    correctIndex,
    optionCount,
  };
}

function stripCodeFences(raw: string): string {
  const trimmed = raw.trim();
  const match = trimmed.match(/^```(?:json|markdown|md)?\s*([\s\S]*?)\s*```$/i);
  return match ? match[1].trim() : trimmed;
}

function parseJsonQuestions(raw: string): Question[] {
  const cleaned = stripCodeFences(raw);
  const parsed = JSON.parse(cleaned) as unknown;
  let list: unknown[] | null = null;
  if (Array.isArray(parsed)) {
    list = parsed;
  } else if (parsed && typeof parsed === 'object') {
    const obj = parsed as Record<string, unknown>;
    if (Array.isArray(obj.questions)) {
      list = obj.questions;
    } else if (Array.isArray(obj.preguntas)) {
      list = obj.preguntas;
    }
  }
  if (!list) {
    return [];
  }
  const results: Question[] = [];
  for (const item of list) {
    if (!item || typeof item !== 'object') {
      continue;
    }
    const obj = item as Record<string, unknown>;
    const text =
      (typeof obj.text === 'string' && obj.text) ||
      (typeof obj.question === 'string' && obj.question) ||
      (typeof obj.pregunta === 'string' && obj.pregunta) ||
      '';
    let options: string[] = [];
    const candidateArray = Array.isArray(obj.options) ? obj.options : Array.isArray(obj.opciones) ? obj.opciones : null;
    if (candidateArray) {
      options = candidateArray.filter((v): v is string => typeof v === 'string');
    } else {
      const a = obj.a ?? obj.A ?? obj.opcionA;
      const b = obj.b ?? obj.B ?? obj.opcionB;
      const c = obj.c ?? obj.C ?? obj.opcionC;
      if (typeof a === 'string') options.push(a);
      if (typeof b === 'string') options.push(b);
      if (typeof c === 'string') options.push(c);
    }
    const rawCorrect = obj.correctIndex ?? obj.correct ?? obj.correcta ?? obj.respuesta ?? obj.answer ?? 0;
    const q = buildQuestion(text, options, rawCorrect);
    if (q) {
      results.push(q);
    }
  }
  return results;
}

function splitMarkdownRow(line: string): string[] {
  const trimmed = line.trim().replace(/^\|/, '').replace(/\|$/, '');
  return trimmed.split('|').map((cell) => cell.trim());
}

function isSeparatorRow(cells: string[]): boolean {
  return cells.length > 0 && cells.every((cell) => /^:?-{2,}:?$/.test(cell));
}

function isHeaderRow(cells: string[]): boolean {
  const first = normalizeText(cells[0] ?? '');
  return first === 'pregunta' || first === 'question' || first === 'texto' || first === '#';
}

function parseMarkdownTable(raw: string): Question[] {
  const lines = raw
    .split(/\r?\n/)
    .map((l) => l.trim())
    .filter((l) => l.includes('|'));
  if (lines.length < 2) {
    return [];
  }
  const results: Question[] = [];
  for (let i = 0; i < lines.length; i++) {
    const cells = splitMarkdownRow(lines[i]);
    if (cells.length < 4) {
      continue;
    }
    if (isSeparatorRow(cells)) {
      continue;
    }
    if (i === 0 && isHeaderRow(cells)) {
      continue;
    }
    if (cells.length === 4) {
      const [text, optA, optB, correct] = cells;
      const q = buildQuestion(text, [optA, optB], correct);
      if (q) results.push(q);
      continue;
    }
    if (cells.length >= 5) {
      const offset = /^\d+$/.test(cells[0]) && cells.length >= 6 ? 1 : 0;
      const text = cells[offset] ?? '';
      const optA = cells[offset + 1] ?? '';
      const optB = cells[offset + 2] ?? '';
      const optC = cells[offset + 3] ?? '';
      const correct = cells[offset + 4] ?? 'A';
      const opts = optC && optC !== '-' ? [optA, optB, optC] : [optA, optB];
      const q = buildQuestion(text, opts, correct);
      if (q) results.push(q);
    }
  }
  return results;
}

export function parseImportedQuestions(raw: string): Question[] {
  const trimmed = stripCodeFences(raw);
  if (!trimmed) {
    throw new Error('Pega un arreglo JSON o una tabla Markdown antes de importar.');
  }
  if (trimmed.startsWith('[') || trimmed.startsWith('{')) {
    try {
      const jsonQuestions = parseJsonQuestions(trimmed);
      if (jsonQuestions.length === 0) {
        throw new Error('El JSON no contiene preguntas válidas con al menos 2 opciones.');
      }
      return jsonQuestions;
    } catch (err) {
      if (err instanceof SyntaxError) {
        throw new Error('El formato JSON es inválido. Verifica comillas, comas y corchetes.');
      }
      throw err;
    }
  }
  const mdQuestions = parseMarkdownTable(trimmed);
  if (mdQuestions.length === 0) {
    throw new Error(
      'No se pudieron detectar preguntas. Usa JSON o una tabla Markdown: | Pregunta | A | B | C | Correcta |'
    );
  }
  return mdQuestions;
}
