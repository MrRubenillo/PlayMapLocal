import { renderOaxacaScene } from '../oaxacaGame';
import { PROJECTOR_HEARTBEAT_MS, SyncBus } from '../sync';
import type { GameMode, GamePhase, GameState, OaxacaPhase, OaxacaSpeed, OaxacaState } from '../types';

const LETTERS = ['A', 'B', 'C'] as const;
const SPEED_LABELS: Record<OaxacaSpeed, string> = {
  slow: 'Lento',
  normal: 'Normal',
  fast: 'Rápido',
};

export function mountProjectorView(root: HTMLElement): void {
  const sync = new SyncBus();
  let renderedMode: GameMode | null = null;
  let renderedQuizPhase: GamePhase | null = null;
  let renderedQuestionKey = '';
  let renderedOaxacaPhase: OaxacaPhase | null = null;
  let renderedOaxacaKey = '';
  let latestOaxacaState: OaxacaState | null = null;
  let oaxacaResizeObserver: ResizeObserver | null = null;

  function teardownOaxacaObserver(): void {
    if (oaxacaResizeObserver) {
      oaxacaResizeObserver.disconnect();
      oaxacaResizeObserver = null;
    }
  }

  function resizeAndDrawOaxacaCanvas(canvas: HTMLCanvasElement, host: HTMLElement): void {
    const rect = host.getBoundingClientRect();
    const availW = Math.max(1, Math.floor(rect.width));
    const availH = Math.max(1, Math.floor(rect.height));
    const dpr = Math.min(2, window.devicePixelRatio || 1);
    const targetAspect = 16 / 9;
    let displayW = availW;
    let displayH = Math.round(availW / targetAspect);
    if (displayH > availH) {
      displayH = availH;
      displayW = Math.round(availH * targetAspect);
    }
    canvas.style.width = `${displayW}px`;
    canvas.style.height = `${displayH}px`;
    const backingW = Math.max(1, Math.round(displayW * dpr));
    const backingH = Math.max(1, Math.round(displayH * dpr));
    if (canvas.width !== backingW || canvas.height !== backingH) {
      canvas.width = backingW;
      canvas.height = backingH;
    }
    if (latestOaxacaState) {
      const ctx = canvas.getContext('2d');
      if (ctx) {
        const safeSidePx = Math.round(backingW * 0.02);
        const safeTopPx = Math.round(backingH * 0.03);
        const safeBottomPx = Math.round(backingH * 0.055);
        renderOaxacaScene(ctx, latestOaxacaState, {
          drawBackground: true,
          drawPointers: true,
          safeSidePx,
          safeTopPx,
          safeBottomPx,
        });
      }
    }
  }

  root.innerHTML = `
    <div class="projector-shell" id="projector-shell">
      <button id="btn-fullscreen" class="projector-fs-btn" type="button" title="Pantalla completa">⛶ Pantalla completa</button>
      <div id="projector-stage" class="projector-stage">
        <div class="projector-idle-card">
          <div class="idle-badge">PLAYMAP LOCAL</div>
          <h1>Esperando conexión con la vista Control…</h1>
          <p>Abre o inicia el juego desde el panel del moderador.</p>
        </div>
      </div>
    </div>
  `;

  const shellEl = document.getElementById('projector-shell') as HTMLDivElement;
  const stageEl = document.getElementById('projector-stage') as HTMLDivElement;
  const fsBtn = document.getElementById('btn-fullscreen') as HTMLButtonElement;

  fsBtn.addEventListener('click', () => {
    if (!document.fullscreenElement) {
      void document.documentElement.requestFullscreen();
    } else {
      void document.exitFullscreen();
    }
  });

  document.addEventListener('fullscreenchange', () => {
    fsBtn.textContent = document.fullscreenElement ? '✕ Salir de pantalla completa' : '⛶ Pantalla completa';
  });

  function updateQuizPlayingDom(state: GameState): void {
    const timeRatio = state.questionTimeSec > 0 ? Math.max(0, Math.min(1, state.timeLeftSec / state.questionTimeSec)) : 0;
    const isLowTime = state.timeLeftSec <= 5 && state.phase === 'playing';
    const progressPct = Math.round(state.dwellProgress * 100);

    const timerBox = stageEl.querySelector('.hud-timer-box');
    const timerValue = stageEl.querySelector('.timer-value');
    const timerFill = stageEl.querySelector('.timer-fill') as HTMLElement | null;
    const scoreStrong = stageEl.querySelector('.hud-score strong');

    if (timerBox) {
      timerBox.classList.toggle('timer-urgent', isLowTime);
    }
    if (timerValue) {
      timerValue.textContent = `${Math.ceil(state.timeLeftSec)}s`;
    }
    if (timerFill) {
      timerFill.style.width = `${Math.round(timeRatio * 100)}%`;
    }
    if (scoreStrong) {
      scoreStrong.textContent = String(state.score);
    }

    const cards = stageEl.querySelectorAll('.answer-card');
    cards.forEach((card, idx) => {
      const isActive = state.phase === 'playing' && state.activeZone === idx;
      const fillPct = isActive ? progressPct : 0;
      card.classList.toggle('is-hovered', isActive);
      const dwellFill = card.querySelector('.card-dwell-fill') as HTMLElement | null;
      const progressBar = card.querySelector('.card-progress-bar') as HTMLElement | null;
      if (dwellFill) {
        dwellFill.style.height = `${fillPct}%`;
      }
      if (progressBar) {
        progressBar.style.width = `${fillPct}%`;
      }
    });
  }

  function renderQuizState(state: GameState): void {
    teardownOaxacaObserver();
    shellEl.classList.remove('mode-oaxaca');
    stageEl.classList.remove('is-oaxaca-active');
    renderedOaxacaPhase = null;
    renderedOaxacaKey = '';

    if (state.phase === 'idle') {
      const idleKey = `idle-${state.bankName}-${state.totalQuestions}-${state.questionTimeSec}`;
      if (renderedMode === 'quiz' && renderedQuizPhase === 'idle' && renderedQuestionKey === idleKey) {
        return;
      }
      renderedMode = 'quiz';
      renderedQuizPhase = 'idle';
      renderedQuestionKey = idleKey;
      stageEl.innerHTML = `
        <div class="projector-idle-card animate-pop">
          <div class="idle-badge">CUESTIONARIO INTERACTIVO</div>
          <h1>${escapeHtml(state.bankName)}</h1>
          <p class="idle-meta">${state.totalQuestions} ${state.totalQuestions === 1 ? 'pregunta lista' : 'preguntas listas'} • ${state.questionTimeSec}s por pregunta</p>
          <div class="idle-pulse">Listo para comenzar</div>
        </div>
      `;
      return;
    }

    if (state.phase === 'finished') {
      const finishKey = `finished-${state.score}-${state.correctCount}-${state.totalQuestions}`;
      if (renderedMode === 'quiz' && renderedQuizPhase === 'finished' && renderedQuestionKey === finishKey) {
        return;
      }
      renderedMode = 'quiz';
      renderedQuizPhase = 'finished';
      renderedQuestionKey = finishKey;
      const accuracy = state.totalQuestions > 0 ? Math.round((state.correctCount / state.totalQuestions) * 100) : 0;
      stageEl.innerHTML = `
        <div class="projector-finish-card animate-pop">
          <div class="idle-badge">¡CUESTIONARIO COMPLETADO!</div>
          <div class="finish-score">${state.score} <span>pts</span></div>
          <div class="finish-stats">
            <div class="finish-stat">
              <strong>${state.correctCount} / ${state.totalQuestions}</strong>
              <span>Aciertos</span>
            </div>
            <div class="finish-stat">
              <strong>${accuracy}%</strong>
              <span>Precisión</span>
            </div>
          </div>
          <p class="idle-meta">${escapeHtml(state.bankName)}</p>
        </div>
      `;
      return;
    }

    const q = state.currentQuestion;
    if (!q) {
      return;
    }

    const qKey = `${state.questionIndex}-${q.id}`;
    if (
      renderedMode === 'quiz' &&
      state.phase === 'playing' &&
      renderedQuizPhase === 'playing' &&
      renderedQuestionKey === qKey
    ) {
      updateQuizPlayingDom(state);
      return;
    }

    const isNewQuestion = renderedMode !== 'quiz' || qKey !== renderedQuestionKey;
    renderedMode = 'quiz';
    renderedQuizPhase = state.phase;
    renderedQuestionKey = qKey;

    const timeRatio = state.questionTimeSec > 0 ? Math.max(0, Math.min(1, state.timeLeftSec / state.questionTimeSec)) : 0;
    const isLowTime = state.timeLeftSec <= 5 && state.phase === 'playing';
    const progressPct = Math.round(state.dwellProgress * 100);

    const cardsHtml = q.options
      .map((optText, idx) => {
        const letter = LETTERS[idx];
        const colorClass = idx === 0 ? 'card-a' : idx === 1 ? 'card-b' : 'card-c';
        const isActive = state.phase === 'playing' && state.activeZone === idx;
        const activeFill = isActive ? progressPct : 0;

        let feedbackClass = '';
        if (state.phase === 'feedback' && state.feedback) {
          if (idx === state.feedback.correctIndex) {
            feedbackClass = 'is-correct-card';
          } else if (state.feedback.selectedIndex === idx && !state.feedback.isCorrect) {
            feedbackClass = 'is-wrong-card';
          } else {
            feedbackClass = 'is-dimmed-card';
          }
        }

        return `
          <div class="answer-card ${colorClass} ${isActive ? 'is-hovered' : ''} ${feedbackClass}">
            <div class="card-dwell-fill" style="height: ${activeFill}%"></div>
            <div class="card-content">
              <div class="card-letter">${letter}</div>
              <div class="card-text">${escapeHtml(optText)}</div>
            </div>
            <div class="card-progress-track">
              <div class="card-progress-bar" style="width: ${activeFill}%"></div>
            </div>
          </div>
        `;
      })
      .join('');

    let feedbackBannerHtml = '';
    if (state.phase === 'feedback' && state.feedback) {
      if (state.feedback.isTimeout) {
        feedbackBannerHtml = `<div class="feedback-toast toast-timeout">¡Tiempo agotado!</div>`;
      } else if (state.feedback.isCorrect) {
        feedbackBannerHtml = `<div class="feedback-toast toast-correct">¡Correcto! +100 pts</div>`;
      } else {
        feedbackBannerHtml = `<div class="feedback-toast toast-wrong">¡Respuesta incorrecta!</div>`;
      }
    }

    const pausedOverlayHtml =
      state.phase === 'paused'
        ? `<div class="paused-overlay"><span>PAUSADO</span></div>`
        : '';

    stageEl.innerHTML = `
      <div class="projector-hud">
        <div class="hud-pill hud-progress">Pregunta ${state.questionIndex + 1} / ${state.totalQuestions}</div>
        <div class="hud-timer-box ${isLowTime ? 'timer-urgent' : ''}">
          <span class="timer-value">${Math.ceil(state.timeLeftSec)}s</span>
          <div class="timer-track">
            <div class="timer-fill" style="width: ${Math.round(timeRatio * 100)}%"></div>
          </div>
        </div>
        <div class="hud-pill hud-score">Puntaje: <strong>${state.score}</strong></div>
      </div>

      <div class="projector-question ${isNewQuestion ? 'animate-question' : ''}">
        <h2>${escapeHtml(q.text)}</h2>
      </div>

      <div class="answer-grid ${q.optionCount === 2 ? 'grid-2' : 'grid-3'}">
        ${cardsHtml}
      </div>

      ${feedbackBannerHtml}
      ${pausedOverlayHtml}
    `;
  }

  function renderOaxacaState(state: OaxacaState): void {
    shellEl.classList.add('mode-oaxaca');
    latestOaxacaState = state;
    renderedQuizPhase = null;
    renderedQuestionKey = '';

    if (state.phase === 'idle') {
      teardownOaxacaObserver();
      stageEl.classList.remove('is-oaxaca-active');
      const idleKey = `oax-idle-${state.durationSec}-${state.speed}`;
      if (renderedMode === 'oaxaca' && renderedOaxacaPhase === 'idle' && renderedOaxacaKey === idleKey) {
        return;
      }
      renderedMode = 'oaxaca';
      renderedOaxacaPhase = 'idle';
      renderedOaxacaKey = idleKey;
      stageEl.innerHTML = `
        <div class="projector-idle-card animate-pop">
          <div class="idle-badge">MODO 2 MANOS</div>
          <h1>Atrapa lo de Oaxaca</h1>
          <p class="idle-meta">Atrapa los alimentos tradicionales (+10 pts) y evita la comida chatarra (-10 pts)</p>
          <p class="idle-meta">${state.durationSec}s • Velocidad ${SPEED_LABELS[state.speed]}</p>
          <div class="idle-pulse">Listo para jugar</div>
        </div>
      `;
      return;
    }

    if (state.phase === 'finished') {
      teardownOaxacaObserver();
      stageEl.classList.remove('is-oaxaca-active');
      const finishKey = `oax-fin-${state.score}-${state.hits}-${state.misses}-${state.bestCombo}`;
      if (renderedMode === 'oaxaca' && renderedOaxacaPhase === 'finished' && renderedOaxacaKey === finishKey) {
        return;
      }
      renderedMode = 'oaxaca';
      renderedOaxacaPhase = 'finished';
      renderedOaxacaKey = finishKey;
      stageEl.innerHTML = `
        <div class="projector-finish-card animate-pop">
          <div class="idle-badge">¡TIEMPO TERMINADO!</div>
          <div class="finish-score">${state.score} <span>pts</span></div>
          <div class="finish-stats">
            <div class="finish-stat">
              <strong>${state.hits}</strong>
              <span>Aciertos</span>
            </div>
            <div class="finish-stat">
              <strong class="stat-coral">${state.misses}</strong>
              <span>Errores</span>
            </div>
            <div class="finish-stat">
              <strong class="stat-gold">x${state.bestCombo}</strong>
              <span>Mejor racha</span>
            </div>
          </div>
          <p class="idle-meta">Atrapa lo de Oaxaca</p>
        </div>
      `;
      return;
    }

    stageEl.classList.add('is-oaxaca-active');
    const existingCanvas = document.getElementById('oaxaca-projector-canvas') as HTMLCanvasElement | null;
    if (renderedMode !== 'oaxaca' || !existingCanvas || (renderedOaxacaPhase !== 'playing' && renderedOaxacaPhase !== 'paused')) {
      teardownOaxacaObserver();
      stageEl.innerHTML = `
        <div class="oaxaca-stage-wrap">
          <div class="oaxaca-hud-bar">
            <div class="oaxaca-floating-hud">
              <div class="hud-pill hud-timer-pill" id="oax-hud-time">${Math.ceil(state.timeLeftSec)}s</div>
              <div class="hud-pill hud-score" id="oax-hud-score">Puntaje: <strong>${state.score}</strong></div>
              <div class="hud-pill hud-combo" id="oax-hud-combo">Racha: <strong>x${state.combo}</strong></div>
            </div>
          </div>
          <div class="oaxaca-canvas-host" id="oaxaca-canvas-host">
            <canvas id="oaxaca-projector-canvas"></canvas>
          </div>
          <div id="oax-paused-overlay" class="paused-overlay ${state.phase === 'paused' ? '' : 'hidden'}">
            <span>PAUSADO</span>
          </div>
        </div>
      `;
      const newCanvas = document.getElementById('oaxaca-projector-canvas') as HTMLCanvasElement | null;
      const newHost = document.getElementById('oaxaca-canvas-host') as HTMLDivElement | null;
      if (newCanvas && newHost) {
        resizeAndDrawOaxacaCanvas(newCanvas, newHost);
        oaxacaResizeObserver = new ResizeObserver(() => {
          resizeAndDrawOaxacaCanvas(newCanvas, newHost);
        });
        oaxacaResizeObserver.observe(newHost);
      }
    }

    renderedMode = 'oaxaca';
    renderedOaxacaPhase = state.phase;
    renderedOaxacaKey = 'oax-active';

    const timeEl = document.getElementById('oax-hud-time');
    const scoreEl = document.getElementById('oax-hud-score');
    const comboEl = document.getElementById('oax-hud-combo');
    const pausedEl = document.getElementById('oax-paused-overlay');
    const canvas = document.getElementById('oaxaca-projector-canvas') as HTMLCanvasElement | null;
    const host = document.getElementById('oaxaca-canvas-host') as HTMLDivElement | null;

    if (timeEl) {
      timeEl.textContent = `${Math.ceil(state.timeLeftSec)}s`;
      timeEl.classList.toggle('oax-time-urgent', state.timeLeftSec <= 10 && state.phase === 'playing');
    }
    if (scoreEl) {
      scoreEl.innerHTML = `Puntaje: <strong>${state.score}</strong>`;
    }
    if (comboEl) {
      comboEl.innerHTML = `Racha: <strong>x${state.combo}</strong>`;
      comboEl.classList.toggle('combo-hot', state.combo >= 3);
    }
    if (pausedEl) {
      pausedEl.classList.toggle('hidden', state.phase !== 'paused');
    }
    if (canvas && host) {
      resizeAndDrawOaxacaCanvas(canvas, host);
    }
  }

  sync.onMessage((msg) => {
    if (msg.type === 'STATE_SYNC') {
      if (msg.mode === 'oaxaca') {
        renderOaxacaState(msg.oaxaca);
      } else {
        renderQuizState(msg.quiz);
      }
    }
  });

  let disconnected = false;
  const heartbeatId = window.setInterval(() => {
    sync.post({ type: 'projector-heartbeat' });
  }, PROJECTOR_HEARTBEAT_MS);

  const notifyDisconnect = () => {
    if (disconnected) {
      return;
    }
    disconnected = true;
    teardownOaxacaObserver();
    window.clearInterval(heartbeatId);
    sync.post({ type: 'projector-disconnect' });
  };

  window.addEventListener('pagehide', notifyDisconnect);
  window.addEventListener('beforeunload', notifyDisconnect);

  sync.post({ type: 'PROJECTOR_READY' });
  sync.post({ type: 'projector-heartbeat' });
  sync.post({ type: 'REQUEST_STATE' });
}

function escapeHtml(text: string): string {
  return text
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}
