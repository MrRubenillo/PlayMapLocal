import { SoundEngine } from '../audio';
import { renderTrackerCanvas } from '../canvasRenderer';
import { createDefaultBank } from '../defaultBank';
import { HandTracker } from '../handTracker';
import { parseImportedQuestions } from '../importer';
import { OAXACA_BAD_ITEMS, OAXACA_GOOD_ITEMS, OaxacaGameEngine } from '../oaxacaGame';
import { getSpriteDataUrl } from '../sprites';
import {
  generateId,
  loadActiveBankId,
  loadBanks,
  loadOaxacaSettings,
  loadSettings,
  saveActiveBankId,
  saveBanks,
  saveOaxacaSettings,
  saveSettings,
} from '../storage';
import { PROJECTOR_TIMEOUT_MS, SyncBus } from '../sync';
import type {
  GameMode,
  GamePhase,
  GameSettings,
  GameState,
  NormalizedPoint,
  OaxacaPhase,
  OaxacaPointer,
  OaxacaSettings,
  OaxacaSpeed,
  OptionCount,
  Question,
  QuestionBank,
  TrackedHand,
} from '../types';

const LETTERS = ['A', 'B', 'C'] as const;
const DWELL_GRACE_MS = 250;

export function mountControlView(root: HTMLElement): void {
  let banks: QuestionBank[] = loadBanks();
  let activeBankId: string = loadActiveBankId(banks);
  let settings: GameSettings = loadSettings();
  let oaxacaSettings: OaxacaSettings = loadOaxacaSettings();

  const sound = new SoundEngine();
  sound.setEnabled(settings.soundEnabled);
  const sync = new SyncBus();
  const tracker = new HandTracker();

  let activeMode: GameMode = 'quiz';

  let phase: GamePhase = 'idle';
  let questionIndex = 0;
  let score = 0;
  let correctCount = 0;
  let timeLeftSec = settings.questionTimeSec;
  let activeZone: number | null = null;
  let dwellElapsed = 0;
  let lostZoneSinceMs: number | null = null;
  let lastTickStage = -1;
  let feedback: GameState['feedback'] = null;
  let feedbackTimerId: number | null = null;

  const oaxacaEngine = new OaxacaGameEngine(oaxacaSettings, {
    onGoodCatch: () => sound.playCorrect(),
    onBadCatch: () => sound.playIncorrect(),
    onFinish: () => sound.playFinish(),
  });

  let projectorConnected = false;
  let lastProjectorHeartbeatMs = 0;
  let cameraActive = false;
  let cameraBusy = false;
  let modelStatus = 'Modelo listo al activar cámara';
  let mouseSimulation = false;
  let mousePointer: NormalizedPoint | null = null;
  let lastHands: TrackedHand[] = [];
  let activeHandSlot: number | null = null;

  let editingQuestionId: string | null = null;
  let draftOptionCount: OptionCount = 3;
  let draftCorrectIndex = 0;

  let lastFrameMs = performance.now();
  let lastSyncSentMs = 0;

  function getActiveBank(): QuestionBank {
    const found = banks.find((b) => b.id === activeBankId);
    if (found) {
      return found;
    }
    activeBankId = banks[0].id;
    saveActiveBankId(activeBankId);
    return banks[0];
  }

  function getCurrentQuestion(): Question | null {
    const bank = getActiveBank();
    if (questionIndex >= 0 && questionIndex < bank.questions.length) {
      return bank.questions[questionIndex];
    }
    return null;
  }

  function buildGameState(): GameState {
    const bank = getActiveBank();
    const currentQuestion = phase === 'idle' || phase === 'finished' ? bank.questions[0] ?? null : getCurrentQuestion();
    const dwellProgress = settings.dwellTimeSec > 0 ? Math.min(1, dwellElapsed / settings.dwellTimeSec) : 0;
    return {
      phase,
      bankName: bank.name,
      questionIndex,
      totalQuestions: bank.questions.length,
      currentQuestion,
      score,
      correctCount,
      timeLeftSec: Math.max(0, timeLeftSec),
      questionTimeSec: settings.questionTimeSec,
      activeZone,
      dwellProgress,
      feedback,
    };
  }

  function broadcastState(force = false): void {
    const now = performance.now();
    if (!force && now - lastSyncSentMs < 28) {
      return;
    }
    lastSyncSentMs = now;
    sync.post({
      type: 'STATE_SYNC',
      mode: activeMode,
      quiz: buildGameState(),
      oaxaca: oaxacaEngine.getState(),
    });
  }

  function clearFeedbackTimer(): void {
    if (feedbackTimerId !== null) {
      window.clearTimeout(feedbackTimerId);
      feedbackTimerId = null;
    }
  }

  const goodCatalogHtml = OAXACA_GOOD_ITEMS.map(
    (entry) =>
      `<span class="catalog-chip catalog-good"><img class="catalog-sprite-img" src="${getSpriteDataUrl(entry.spriteId)}" alt="${escapeHtml(entry.label)}" />${escapeHtml(entry.label)}</span>`
  ).join('');
  const badCatalogHtml = OAXACA_BAD_ITEMS.map(
    (entry) =>
      `<span class="catalog-chip catalog-bad"><img class="catalog-sprite-img" src="${getSpriteDataUrl(entry.spriteId)}" alt="${escapeHtml(entry.label)}" />${escapeHtml(entry.label)}</span>`
  ).join('');

  root.innerHTML = `
    <div class="control-shell">
      <header class="topbar">
        <div class="brand-group">
          <div class="brand-badge">PM</div>
          <div>
            <h1 class="brand-title">PlayMap Local</h1>
            <p class="brand-subtitle">Control interactivo offline</p>
          </div>
        </div>
        <div class="mode-switcher" role="tablist" aria-label="Modo de juego">
          <button id="btn-mode-quiz" class="mode-btn active" type="button">Cuestionario</button>
          <button id="btn-mode-oaxaca" class="mode-btn" type="button">Atrapa lo de Oaxaca</button>
        </div>
        <div class="topbar-actions">
          <span id="projector-status" class="status-pill status-offline">Proyector desconectado</span>
          <button id="btn-sound" class="btn btn-secondary" type="button"></button>
          <button id="btn-open-projector" class="btn btn-accent" type="button">Abrir proyector</button>
        </div>
      </header>

      <main class="control-grid">
        <section class="panel stage-panel">
          <div class="panel-header">
            <h2 id="stage-title">Vista de Cámara — Cuestionario</h2>
            <div class="status-group">
              <span id="hands-count-chip" class="chip chip-neutral">0 manos</span>
              <span id="model-status" class="chip chip-muted">Modelo listo al activar cámara</span>
            </div>
          </div>

          <div class="canvas-wrapper">
            <video id="webcam-video" playsinline muted class="hidden-video"></video>
            <canvas id="tracker-canvas" width="960" height="540"></canvas>
          </div>

          <div class="toolbar-row">
            <button id="btn-camera" class="btn btn-secondary" type="button">Activar cámara</button>
            <button id="btn-mouse-sim" class="btn btn-secondary" type="button">Simulación con mouse: OFF</button>
          </div>

          <div class="mini-preview" id="live-preview"></div>
        </section>

        <aside class="panel dock-panel">
          <div id="quiz-controls">
            <div class="panel-header">
              <h2>Controles de Partida</h2>
              <span id="quiz-phase-chip" class="chip chip-neutral">En espera</span>
            </div>

            <div class="playback-bar">
              <button id="btn-start" class="btn btn-accent" type="button">Iniciar</button>
              <button id="btn-pause" class="btn btn-secondary" type="button" disabled>Pausar</button>
              <button id="btn-next" class="btn btn-secondary" type="button" disabled>Siguiente</button>
              <button id="btn-reset" class="btn btn-danger-outline" type="button">Reiniciar</button>
            </div>

            <div class="settings-stack">
              <label class="setting-field">
                <span>Tiempo por pregunta (s)</span>
                <input id="input-question-time" type="number" min="5" max="120" step="1" />
              </label>
              <label class="setting-field">
                <span>Confirmación / Dwell-time (s)</span>
                <input id="input-dwell-time" type="number" min="0.4" max="5" step="0.1" />
              </label>
            </div>

            <div class="bank-summary-card">
              <div class="bank-summary-meta">
                <span class="bank-summary-label">Banco activo</span>
                <strong id="active-bank-name" class="bank-summary-title">—</strong>
                <span id="active-bank-count" class="bank-summary-sub">0 preguntas</span>
              </div>
              <button id="btn-open-drawer" class="btn btn-secondary btn-block" type="button">
                Gestionar preguntas (0)
              </button>
            </div>

            <p class="dock-note">
              Si hay 2 manos visibles, la mano más alta en pantalla selecciona la respuesta.
            </p>
          </div>

          <div id="oaxaca-controls" class="hidden">
            <div class="panel-header">
              <h2>Atrapa lo de Oaxaca</h2>
              <span id="oax-phase-chip" class="chip chip-neutral">En espera</span>
            </div>

            <div class="playback-bar">
              <button id="btn-oax-start" class="btn btn-accent" type="button">Iniciar</button>
              <button id="btn-oax-pause" class="btn btn-secondary" type="button" disabled>Pausar</button>
              <button id="btn-oax-reset" class="btn btn-danger-outline" type="button">Reiniciar</button>
            </div>

            <div class="settings-stack">
              <label class="setting-field">
                <span>Duración (s)</span>
                <div class="preset-wrap">
                  <button type="button" class="btn-mini preset-dur" data-dur="45">45s</button>
                  <button type="button" class="btn-mini preset-dur" data-dur="60">60s</button>
                  <input id="input-oax-duration" type="number" min="15" max="180" step="5" />
                </div>
              </label>
              <label class="setting-field">
                <span>Velocidad</span>
                <select id="select-oax-speed" class="select-input compact-select">
                  <option value="slow">Lento</option>
                  <option value="normal">Normal</option>
                  <option value="fast">Rápido</option>
                </select>
              </label>
            </div>

            <div class="catalog-section">
              <h3 class="catalog-heading good-heading">Buenos (+10 pts y combo)</h3>
              <div class="catalog-grid">${goodCatalogHtml}</div>
            </div>

            <div class="catalog-section">
              <h3 class="catalog-heading bad-heading">Evitar (-10 pts)</h3>
              <div class="catalog-grid">${badCatalogHtml}</div>
            </div>
          </div>
        </aside>
      </main>
    </div>

    <div id="drawer-backdrop" class="drawer-backdrop hidden">
      <aside class="drawer-panel" role="dialog" aria-modal="true" aria-label="Gestionar bancos y preguntas">
        <div class="drawer-header">
          <div>
            <h2>Bancos y Preguntas</h2>
            <p id="question-count-badge" class="drawer-subtitle">0 preguntas</p>
          </div>
          <button id="btn-close-drawer" class="icon-close" type="button">✕</button>
        </div>

        <div class="drawer-controls">
          <select id="select-bank" class="select-input"></select>
          <div class="bank-actions-row">
            <button id="btn-new-bank" class="btn btn-sm btn-secondary" type="button">+ Nuevo banco</button>
            <button id="btn-rename-bank" class="btn btn-sm btn-secondary" type="button">Renombrar</button>
            <button id="btn-delete-bank" class="btn btn-sm btn-danger-outline" type="button">Eliminar</button>
            <button id="btn-restore-bank" class="btn btn-sm btn-secondary" type="button">Restaurar ejemplo</button>
          </div>
          <div class="question-actions-row">
            <button id="btn-new-question" class="btn btn-accent" type="button">+ Nueva pregunta</button>
            <button id="btn-import" class="btn btn-secondary" type="button">Importar JSON / Markdown</button>
          </div>
        </div>

        <div id="question-list" class="question-list drawer-list"></div>
      </aside>
    </div>

    <div id="modal-question" class="modal-backdrop hidden">
      <div class="modal-card">
        <div class="modal-header">
          <h3 id="modal-question-title">Nueva pregunta</h3>
          <button id="btn-close-q-modal" class="icon-close" type="button">✕</button>
        </div>
        <form id="form-question" class="modal-body">
          <label class="form-label">
            <span>Texto de la pregunta</span>
            <textarea id="q-text-input" rows="3" required placeholder="Escribe aquí la pregunta..."></textarea>
          </label>

          <div class="form-label">
            <span>Cantidad de opciones</span>
            <div class="segmented-control">
              <button id="btn-mode-2" type="button" class="seg-btn">2 opciones (Sí / No)</button>
              <button id="btn-mode-3" type="button" class="seg-btn active">3 opciones (A / B / C)</button>
            </div>
          </div>

          <div class="options-editor" id="options-editor">
            <div class="option-input-row">
              <button type="button" class="correct-pick" data-idx="0">A</button>
              <input id="opt-input-0" type="text" required placeholder="Opción A" />
            </div>
            <div class="option-input-row">
              <button type="button" class="correct-pick" data-idx="1">B</button>
              <input id="opt-input-1" type="text" required placeholder="Opción B" />
            </div>
            <div class="option-input-row" id="opt-row-2">
              <button type="button" class="correct-pick" data-idx="2">C</button>
              <input id="opt-input-2" type="text" placeholder="Opción C" />
            </div>
          </div>
          <p class="form-hint">Haz clic en la letra (A, B o C) para marcar la respuesta correcta.</p>

          <div class="modal-footer">
            <button id="btn-cancel-q-modal" class="btn btn-secondary" type="button">Cancelar</button>
            <button class="btn btn-accent" type="submit">Guardar pregunta</button>
          </div>
        </form>
      </div>
    </div>

    <div id="modal-import" class="modal-backdrop hidden">
      <div class="modal-card modal-card-wide">
        <div class="modal-header">
          <h3>Importar preguntas (JSON o Tabla Markdown)</h3>
          <button id="btn-close-import-modal" class="icon-close" type="button">✕</button>
        </div>
        <div class="modal-body">
          <p class="form-hint">Pega directamente la salida de cualquier IA en JSON o en tabla Markdown.</p>
          <textarea
            id="import-textarea"
            rows="10"
            placeholder='Ejemplo JSON:
[
  { "pregunta": "¿Capital de Jalisco?", "opciones": ["Guadalajara", "Zapopan", "Tequila"], "correcta": "A" },
  { "pregunta": "¿El sol es una estrella?", "opciones": ["Sí", "No"], "correcta": "Sí" }
]

Ejemplo Tabla Markdown:
| Pregunta | A | B | C | Correcta |
| --- | --- | --- | --- | --- |
| ¿Cuál es el río más largo de México? | Bravo | Lerma | Usumacinta | A |'
          ></textarea>
          <label class="checkbox-row">
            <input id="import-replace-check" type="checkbox" />
            <span>Reemplazar todas las preguntas del banco actual (si no se marca, se agregan al final)</span>
          </label>
          <div id="import-error" class="error-banner hidden"></div>
          <div class="modal-footer">
            <button id="btn-cancel-import" class="btn btn-secondary" type="button">Cancelar</button>
            <button id="btn-confirm-import" class="btn btn-accent" type="button">Importar preguntas</button>
          </div>
        </div>
      </div>
    </div>
  `;

  const videoEl = document.getElementById('webcam-video') as HTMLVideoElement;
  const canvasEl = document.getElementById('tracker-canvas') as HTMLCanvasElement;
  const ctx = canvasEl.getContext('2d')!;

  const btnModeQuiz = document.getElementById('btn-mode-quiz') as HTMLButtonElement;
  const btnModeOaxaca = document.getElementById('btn-mode-oaxaca') as HTMLButtonElement;
  const stageTitleEl = document.getElementById('stage-title') as HTMLHeadingElement;
  const handsCountChip = document.getElementById('hands-count-chip') as HTMLSpanElement;

  const quizControlsEl = document.getElementById('quiz-controls') as HTMLDivElement;
  const oaxacaControlsEl = document.getElementById('oaxaca-controls') as HTMLDivElement;
  const quizPhaseChip = document.getElementById('quiz-phase-chip') as HTMLSpanElement;
  const oaxPhaseChip = document.getElementById('oax-phase-chip') as HTMLSpanElement;
  const livePreviewEl = document.getElementById('live-preview') as HTMLDivElement;

  const projectorStatusEl = document.getElementById('projector-status') as HTMLSpanElement;
  const modelStatusEl = document.getElementById('model-status') as HTMLSpanElement;
  const btnSound = document.getElementById('btn-sound') as HTMLButtonElement;
  const btnOpenProjector = document.getElementById('btn-open-projector') as HTMLButtonElement;
  const btnCamera = document.getElementById('btn-camera') as HTMLButtonElement;
  const btnMouseSim = document.getElementById('btn-mouse-sim') as HTMLButtonElement;

  const btnStart = document.getElementById('btn-start') as HTMLButtonElement;
  const btnPause = document.getElementById('btn-pause') as HTMLButtonElement;
  const btnNext = document.getElementById('btn-next') as HTMLButtonElement;
  const btnReset = document.getElementById('btn-reset') as HTMLButtonElement;

  const inputQuestionTime = document.getElementById('input-question-time') as HTMLInputElement;
  const inputDwellTime = document.getElementById('input-dwell-time') as HTMLInputElement;

  const activeBankNameEl = document.getElementById('active-bank-name') as HTMLElement;
  const activeBankCountEl = document.getElementById('active-bank-count') as HTMLSpanElement;
  const btnOpenDrawer = document.getElementById('btn-open-drawer') as HTMLButtonElement;
  const drawerBackdrop = document.getElementById('drawer-backdrop') as HTMLDivElement;
  const btnCloseDrawer = document.getElementById('btn-close-drawer') as HTMLButtonElement;

  const btnOaxStart = document.getElementById('btn-oax-start') as HTMLButtonElement;
  const btnOaxPause = document.getElementById('btn-oax-pause') as HTMLButtonElement;
  const btnOaxReset = document.getElementById('btn-oax-reset') as HTMLButtonElement;
  const inputOaxDuration = document.getElementById('input-oax-duration') as HTMLInputElement;
  const selectOaxSpeed = document.getElementById('select-oax-speed') as HTMLSelectElement;
  const presetDurationButtons = Array.from(document.querySelectorAll('.preset-dur')) as HTMLButtonElement[];

  const selectBank = document.getElementById('select-bank') as HTMLSelectElement;
  const questionCountBadge = document.getElementById('question-count-badge') as HTMLParagraphElement;
  const questionListEl = document.getElementById('question-list') as HTMLDivElement;

  const btnNewBank = document.getElementById('btn-new-bank') as HTMLButtonElement;
  const btnRenameBank = document.getElementById('btn-rename-bank') as HTMLButtonElement;
  const btnDeleteBank = document.getElementById('btn-delete-bank') as HTMLButtonElement;
  const btnRestoreBank = document.getElementById('btn-restore-bank') as HTMLButtonElement;
  const btnNewQuestion = document.getElementById('btn-new-question') as HTMLButtonElement;
  const btnImport = document.getElementById('btn-import') as HTMLButtonElement;

  const modalQuestion = document.getElementById('modal-question') as HTMLDivElement;
  const modalQuestionTitle = document.getElementById('modal-question-title') as HTMLHeadingElement;
  const formQuestion = document.getElementById('form-question') as HTMLFormElement;
  const qTextInput = document.getElementById('q-text-input') as HTMLTextAreaElement;
  const btnMode2 = document.getElementById('btn-mode-2') as HTMLButtonElement;
  const btnMode3 = document.getElementById('btn-mode-3') as HTMLButtonElement;
  const optRow2 = document.getElementById('opt-row-2') as HTMLDivElement;
  const optInput0 = document.getElementById('opt-input-0') as HTMLInputElement;
  const optInput1 = document.getElementById('opt-input-1') as HTMLInputElement;
  const optInput2 = document.getElementById('opt-input-2') as HTMLInputElement;
  const correctPickButtons = Array.from(document.querySelectorAll('.correct-pick')) as HTMLButtonElement[];

  const modalImport = document.getElementById('modal-import') as HTMLDivElement;
  const importTextarea = document.getElementById('import-textarea') as HTMLTextAreaElement;
  const importReplaceCheck = document.getElementById('import-replace-check') as HTMLInputElement;
  const importErrorEl = document.getElementById('import-error') as HTMLDivElement;

  function openDrawer(): void {
    drawerBackdrop.classList.remove('hidden');
  }

  function closeDrawer(): void {
    drawerBackdrop.classList.add('hidden');
  }

  function renderSoundButton(): void {
    btnSound.textContent = settings.soundEnabled ? 'Sonido: ON' : 'Sonido: OFF';
  }

  function renderProjectorStatus(): void {
    projectorStatusEl.textContent = projectorConnected ? 'Proyector conectado' : 'Proyector desconectado';
    projectorStatusEl.className = `status-pill ${projectorConnected ? 'status-online' : 'status-offline'}`;
  }

  function renderModeLayout(): void {
    const isQuiz = activeMode === 'quiz';
    btnModeQuiz.classList.toggle('active', isQuiz);
    btnModeOaxaca.classList.toggle('active', !isQuiz);
    stageTitleEl.textContent = isQuiz
      ? 'Vista de Cámara — Cuestionario'
      : 'Vista de Cámara — Atrapa lo de Oaxaca';
    quizControlsEl.classList.toggle('hidden', !isQuiz);
    oaxacaControlsEl.classList.toggle('hidden', isQuiz);
    if (!isQuiz) {
      closeDrawer();
    }
  }

  function renderModeControls(): void {
    modelStatusEl.textContent = modelStatus;
    btnCamera.textContent = cameraBusy
      ? 'Cargando modelo...'
      : cameraActive
        ? 'Desactivar cámara'
        : 'Activar cámara';
    btnCamera.disabled = cameraBusy;
    btnCamera.className = `btn ${cameraActive ? 'btn-danger-outline' : 'btn-secondary'}`;

    btnMouseSim.textContent = `Simulación con mouse: ${mouseSimulation ? 'ON' : 'OFF'}`;
    btnMouseSim.className = `btn ${mouseSimulation ? 'btn-toggle-active' : 'btn-secondary'}`;
    canvasEl.style.cursor = mouseSimulation ? 'crosshair' : 'default';
  }

  function renderHandsCountChip(): void {
    const count = cameraActive ? lastHands.length : mouseSimulation && mousePointer ? 1 : 0;
    handsCountChip.textContent = count === 1 ? '1 mano' : `${count} manos`;
  }

  function renderPlaybackControls(): void {
    const bank = getActiveBank();
    const hasQuestions = bank.questions.length > 0;
    btnStart.disabled = !hasQuestions || phase === 'playing' || phase === 'feedback';
    btnPause.disabled = phase !== 'playing' && phase !== 'paused';
    btnPause.textContent = phase === 'paused' ? 'Reanudar' : 'Pausar';
    btnNext.disabled = phase === 'idle' || phase === 'finished' || !hasQuestions;
    btnReset.disabled = phase === 'idle' && score === 0 && questionIndex === 0;

    const phaseLabels: Record<GamePhase, string> = {
      idle: 'En espera',
      playing: 'En juego',
      paused: 'Pausado',
      feedback: 'Resultado',
      finished: 'Finalizado',
    };
    quizPhaseChip.textContent = phaseLabels[phase];
    quizPhaseChip.className = `chip ${phase === 'playing' ? 'chip-emerald' : phase === 'paused' ? 'chip-amber' : 'chip-neutral'}`;
  }

  function renderOaxacaControls(): void {
    const oaxPhase = oaxacaEngine.getPhase();
    btnOaxStart.disabled = oaxPhase === 'playing';
    btnOaxPause.disabled = oaxPhase !== 'playing' && oaxPhase !== 'paused';
    btnOaxPause.textContent = oaxPhase === 'paused' ? 'Reanudar' : 'Pausar';
    btnOaxReset.disabled = oaxPhase === 'idle';

    const phaseLabels: Record<OaxacaPhase, string> = {
      idle: 'En espera',
      playing: 'En juego',
      paused: 'Pausado',
      finished: 'Finalizado',
    };
    oaxPhaseChip.textContent = phaseLabels[oaxPhase];
    oaxPhaseChip.className = `chip ${oaxPhase === 'playing' ? 'chip-emerald' : oaxPhase === 'paused' ? 'chip-amber' : 'chip-neutral'}`;
  }

  function renderLivePreview(): void {
    if (activeMode === 'quiz') {
      const bank = getActiveBank();
      const q = getCurrentQuestion();
      const pct = settings.dwellTimeSec > 0 ? Math.round(Math.min(1, dwellElapsed / settings.dwellTimeSec) * 100) : 0;
      const zoneLabel = activeZone !== null ? LETTERS[activeZone] : '—';
      const handLabel = activeHandSlot !== null ? `M${activeHandSlot + 1}` : mouseSimulation && mousePointer ? 'Mouse' : '—';

      livePreviewEl.innerHTML = `
        <div class="mini-stats">
          <span><strong>Pregunta:</strong> ${bank.questions.length ? `${Math.min(questionIndex + 1, bank.questions.length)}/${bank.questions.length}` : '0/0'}</span>
          <span><strong>Puntaje:</strong> ${score}</span>
          <span><strong>Tiempo:</strong> ${Math.ceil(timeLeftSec)}s</span>
          <span><strong>Mano:</strong> ${handLabel}</span>
          <span><strong>Zona:</strong> ${zoneLabel} (${pct}%)</span>
        </div>
        <div class="mini-question">${q ? escapeHtml(q.text) : 'Agrega preguntas en "Gestionar preguntas" para comenzar.'}</div>
      `;
      return;
    }

    const state = oaxacaEngine.getState();
    const speedLabels: Record<OaxacaSpeed, string> = {
      slow: 'Lento',
      normal: 'Normal',
      fast: 'Rápido',
    };

    livePreviewEl.innerHTML = `
      <div class="mini-stats">
        <span><strong>Tiempo:</strong> ${Math.ceil(state.timeLeftSec)}s</span>
        <span><strong>Puntaje:</strong> ${state.score}</span>
        <span><strong>Combo:</strong> x${state.combo}</span>
        <span><strong>Aciertos:</strong> ${state.hits}</span>
        <span><strong>Errores:</strong> ${state.misses}</span>
        <span><strong>Velocidad:</strong> ${speedLabels[state.speed]}</span>
      </div>
      <div class="mini-question">Atrapa los alimentos tradicionales de Oaxaca con ambas manos y evita la comida chatarra.</div>
    `;
  }

  function renderBankSummary(): void {
    const bank = getActiveBank();
    const count = bank.questions.length;
    const label = `${count} ${count === 1 ? 'pregunta' : 'preguntas'}`;
    activeBankNameEl.textContent = bank.name;
    activeBankCountEl.textContent = label;
    btnOpenDrawer.textContent = `Gestionar preguntas (${count})`;
    questionCountBadge.textContent = `${bank.name} · ${label}`;
  }

  function renderBankSelector(): void {
    selectBank.innerHTML = '';
    for (const bank of banks) {
      const opt = document.createElement('option');
      opt.value = bank.id;
      opt.textContent = `${bank.name} (${bank.questions.length})`;
      if (bank.id === activeBankId) {
        opt.selected = true;
      }
      selectBank.appendChild(opt);
    }
    btnDeleteBank.disabled = banks.length <= 1;
    renderBankSummary();
  }

  function renderQuestionList(): void {
    const bank = getActiveBank();
    renderBankSummary();
    if (bank.questions.length === 0) {
      questionListEl.innerHTML = `
        <div class="empty-state">
          Este banco no tiene preguntas todavía. Crea una nueva o importa JSON / Markdown.
        </div>
      `;
      return;
    }

    questionListEl.innerHTML = bank.questions
      .map((q, idx) => {
        const isCurrent = (phase === 'playing' || phase === 'paused' || phase === 'feedback') && idx === questionIndex;
        const optionsSummary = q.options
          .map(
            (opt, optIdx) =>
              `<span class="q-opt-pill ${optIdx === q.correctIndex ? 'is-correct' : ''}">${LETTERS[optIdx]}: ${escapeHtml(opt)}</span>`
          )
          .join('');
        return `
          <article class="question-item ${isCurrent ? 'is-current' : ''}">
            <div class="q-item-top">
              <span class="q-num">#${idx + 1}</span>
              <span class="chip chip-neutral">${q.optionCount === 2 ? 'Sí / No' : '3 opciones'}</span>
              <div class="q-item-actions">
                <button class="btn-mini" data-action="edit" data-id="${q.id}" type="button">Editar</button>
                <button class="btn-mini btn-mini-danger" data-action="delete" data-id="${q.id}" type="button">Borrar</button>
              </div>
            </div>
            <p class="q-item-text">${escapeHtml(q.text)}</p>
            <div class="q-item-options">${optionsSummary}</div>
          </article>
        `;
      })
      .join('');
  }

  function renderAllUi(): void {
    renderSoundButton();
    renderProjectorStatus();
    renderModeLayout();
    renderModeControls();
    renderHandsCountChip();
    renderPlaybackControls();
    renderOaxacaControls();
    renderLivePreview();
    renderBankSelector();
    renderQuestionList();
  }

  function switchMode(nextMode: GameMode): void {
    if (activeMode === nextMode) {
      return;
    }
    if (activeMode === 'quiz' && phase === 'playing') {
      phase = 'paused';
    }
    if (activeMode === 'oaxaca' && oaxacaEngine.getPhase() === 'playing') {
      oaxacaEngine.pause();
    }
    activeMode = nextMode;
    activeZone = null;
    dwellElapsed = 0;
    lostZoneSinceMs = null;
    lastTickStage = -1;
    renderModeLayout();
    renderPlaybackControls();
    renderOaxacaControls();
    renderLivePreview();
    broadcastState(true);
  }

  function startGame(): void {
    const bank = getActiveBank();
    if (bank.questions.length === 0) {
      return;
    }
    clearFeedbackTimer();
    questionIndex = 0;
    score = 0;
    correctCount = 0;
    timeLeftSec = settings.questionTimeSec;
    activeZone = null;
    dwellElapsed = 0;
    lostZoneSinceMs = null;
    lastTickStage = -1;
    feedback = null;
    phase = 'playing';
    renderPlaybackControls();
    renderLivePreview();
    renderQuestionList();
    broadcastState(true);
  }

  function advanceQuestion(): void {
    clearFeedbackTimer();
    const bank = getActiveBank();
    if (questionIndex + 1 >= bank.questions.length) {
      phase = 'finished';
      activeZone = null;
      dwellElapsed = 0;
      lostZoneSinceMs = null;
      lastTickStage = -1;
      feedback = null;
      sound.playFinish();
    } else {
      questionIndex += 1;
      timeLeftSec = settings.questionTimeSec;
      activeZone = null;
      dwellElapsed = 0;
      lostZoneSinceMs = null;
      lastTickStage = -1;
      feedback = null;
      phase = 'playing';
    }
    renderPlaybackControls();
    renderLivePreview();
    renderQuestionList();
    broadcastState(true);
  }

  function resolveAnswer(selectedIndex: number | null, isTimeout: boolean): void {
    if (phase !== 'playing') {
      return;
    }
    const q = getCurrentQuestion();
    if (!q) {
      return;
    }
    const isCorrect = !isTimeout && selectedIndex === q.correctIndex;
    if (isCorrect) {
      score += 100;
      correctCount += 1;
      sound.playCorrect();
    } else if (isTimeout) {
      sound.playTimeout();
    } else {
      sound.playIncorrect();
    }

    feedback = {
      selectedIndex,
      correctIndex: q.correctIndex,
      isCorrect,
      isTimeout,
    };
    phase = 'feedback';
    dwellElapsed = 0;
    lostZoneSinceMs = null;
    lastTickStage = -1;
    renderPlaybackControls();
    renderLivePreview();
    broadcastState(true);

    clearFeedbackTimer();
    feedbackTimerId = window.setTimeout(() => {
      advanceQuestion();
    }, 2500);
  }

  function resetGame(): void {
    clearFeedbackTimer();
    phase = 'idle';
    questionIndex = 0;
    score = 0;
    correctCount = 0;
    timeLeftSec = settings.questionTimeSec;
    activeZone = null;
    dwellElapsed = 0;
    lostZoneSinceMs = null;
    lastTickStage = -1;
    feedback = null;
    renderPlaybackControls();
    renderLivePreview();
    renderQuestionList();
    broadcastState(true);
  }

  function openQuestionModal(question?: Question): void {
    editingQuestionId = question ? question.id : null;
    modalQuestionTitle.textContent = question ? 'Editar pregunta' : 'Nueva pregunta';
    qTextInput.value = question ? question.text : '';
    draftOptionCount = question ? question.optionCount : 3;
    draftCorrectIndex = question ? question.correctIndex : 0;
    optInput0.value = question ? question.options[0] ?? '' : '';
    optInput1.value = question ? question.options[1] ?? '' : '';
    optInput2.value = question ? question.options[2] ?? '' : '';
    syncQuestionModalMode();
    modalQuestion.classList.remove('hidden');
    qTextInput.focus();
  }

  function syncQuestionModalMode(): void {
    btnMode2.classList.toggle('active', draftOptionCount === 2);
    btnMode3.classList.toggle('active', draftOptionCount === 3);
    optRow2.classList.toggle('hidden', draftOptionCount === 2);
    optInput2.required = draftOptionCount === 3;
    if (draftOptionCount === 2) {
      if (!optInput0.value.trim()) optInput0.value = 'Sí';
      if (!optInput1.value.trim()) optInput1.value = 'No';
      if (draftCorrectIndex > 1) draftCorrectIndex = 0;
    }
    for (const btn of correctPickButtons) {
      const idx = Number(btn.dataset.idx);
      btn.classList.toggle('is-selected', idx === draftCorrectIndex);
    }
  }

  function closeQuestionModal(): void {
    modalQuestion.classList.add('hidden');
    editingQuestionId = null;
  }

  function openImportModal(): void {
    importTextarea.value = '';
    importErrorEl.textContent = '';
    importErrorEl.classList.add('hidden');
    importReplaceCheck.checked = false;
    modalImport.classList.remove('hidden');
    importTextarea.focus();
  }

  function closeImportModal(): void {
    modalImport.classList.add('hidden');
  }

  async function toggleCamera(): Promise<void> {
    if (cameraBusy) {
      return;
    }
    if (cameraActive) {
      tracker.stopCamera(videoEl);
      cameraActive = false;
      lastHands = [];
      activeHandSlot = null;
      modelStatus = 'Cámara desactivada';
      renderModeControls();
      renderHandsCountChip();
      return;
    }
    cameraBusy = true;
    modelStatus = 'Cargando modelo MediaPipe local...';
    renderModeControls();
    try {
      await tracker.init();
      modelStatus = 'Iniciando webcam...';
      renderModeControls();
      await tracker.startCamera(videoEl);
      cameraActive = true;
      mouseSimulation = false;
      mousePointer = null;
      modelStatus = 'Detección de 2 manos activa';
    } catch (err) {
      tracker.stopCamera(videoEl);
      cameraActive = false;
      lastHands = [];
      activeHandSlot = null;
      const message = err instanceof Error ? err.message : 'No se pudo iniciar la cámara.';
      modelStatus = `Error: ${message}`;
    } finally {
      cameraBusy = false;
      renderModeControls();
      renderHandsCountChip();
    }
  }

  inputQuestionTime.value = String(settings.questionTimeSec);
  inputDwellTime.value = String(settings.dwellTimeSec);
  inputOaxDuration.value = String(oaxacaSettings.durationSec);
  selectOaxSpeed.value = oaxacaSettings.speed;

  btnModeQuiz.addEventListener('click', () => switchMode('quiz'));
  btnModeOaxaca.addEventListener('click', () => switchMode('oaxaca'));

  btnOpenDrawer.addEventListener('click', openDrawer);
  btnCloseDrawer.addEventListener('click', closeDrawer);
  drawerBackdrop.addEventListener('click', (ev) => {
    if (ev.target === drawerBackdrop) {
      closeDrawer();
    }
  });

  window.addEventListener('keydown', (ev) => {
    if (ev.key !== 'Escape') {
      return;
    }
    if (!modalQuestion.classList.contains('hidden')) {
      closeQuestionModal();
      return;
    }
    if (!modalImport.classList.contains('hidden')) {
      closeImportModal();
      return;
    }
    if (!drawerBackdrop.classList.contains('hidden')) {
      closeDrawer();
    }
  });

  inputQuestionTime.addEventListener('change', () => {
    const val = Math.max(5, Math.min(120, Math.round(Number(inputQuestionTime.value) || 15)));
    settings.questionTimeSec = val;
    inputQuestionTime.value = String(val);
    saveSettings(settings);
    if (phase === 'idle') {
      timeLeftSec = val;
      renderLivePreview();
    }
    broadcastState(true);
  });

  inputDwellTime.addEventListener('change', () => {
    const raw = Number(inputDwellTime.value) || 1.5;
    const val = Math.max(0.4, Math.min(5, Math.round(raw * 10) / 10));
    settings.dwellTimeSec = val;
    inputDwellTime.value = String(val);
    saveSettings(settings);
    broadcastState(true);
  });

  inputOaxDuration.addEventListener('change', () => {
    const val = Math.max(15, Math.min(180, Math.round(Number(inputOaxDuration.value) || 60)));
    oaxacaSettings.durationSec = val;
    inputOaxDuration.value = String(val);
    saveOaxacaSettings(oaxacaSettings);
    oaxacaEngine.updateSettings(oaxacaSettings);
    renderLivePreview();
    broadcastState(true);
  });

  for (const btn of presetDurationButtons) {
    btn.addEventListener('click', () => {
      const val = Number(btn.dataset.dur) || 60;
      oaxacaSettings.durationSec = val;
      inputOaxDuration.value = String(val);
      saveOaxacaSettings(oaxacaSettings);
      oaxacaEngine.updateSettings(oaxacaSettings);
      renderLivePreview();
      broadcastState(true);
    });
  }

  selectOaxSpeed.addEventListener('change', () => {
    oaxacaSettings.speed = selectOaxSpeed.value as OaxacaSpeed;
    saveOaxacaSettings(oaxacaSettings);
    oaxacaEngine.updateSettings(oaxacaSettings);
    renderLivePreview();
    broadcastState(true);
  });

  btnSound.addEventListener('click', () => {
    settings.soundEnabled = !settings.soundEnabled;
    sound.setEnabled(settings.soundEnabled);
    saveSettings(settings);
    renderSoundButton();
  });

  btnOpenProjector.addEventListener('click', () => {
    const url = `${window.location.pathname}?view=output`;
    window.open(url, 'playmap-projector', 'width=1280,height=720');
  });

  btnCamera.addEventListener('click', () => {
    void toggleCamera();
  });

  btnMouseSim.addEventListener('click', () => {
    if (cameraBusy) {
      return;
    }
    mouseSimulation = !mouseSimulation;
    if (mouseSimulation && cameraActive) {
      tracker.stopCamera(videoEl);
      cameraActive = false;
      lastHands = [];
      activeHandSlot = null;
      modelStatus = 'Cámara desactivada (modo mouse activo)';
    }
    if (!mouseSimulation) {
      mousePointer = null;
    }
    renderModeControls();
    renderHandsCountChip();
  });

  canvasEl.addEventListener('pointermove', (ev) => {
    if (!mouseSimulation || cameraActive) {
      return;
    }
    const rect = canvasEl.getBoundingClientRect();
    if (rect.width <= 0 || rect.height <= 0) {
      return;
    }
    mousePointer = {
      x: Math.max(0, Math.min(1, (ev.clientX - rect.left) / rect.width)),
      y: Math.max(0, Math.min(1, (ev.clientY - rect.top) / rect.height)),
    };
  });

  canvasEl.addEventListener('pointerleave', () => {
    mousePointer = null;
  });

  btnStart.addEventListener('click', startGame);
  btnPause.addEventListener('click', () => {
    if (phase === 'playing') {
      phase = 'paused';
    } else if (phase === 'paused') {
      phase = 'playing';
    }
    renderPlaybackControls();
    renderLivePreview();
    broadcastState(true);
  });
  btnNext.addEventListener('click', advanceQuestion);
  btnReset.addEventListener('click', resetGame);

  btnOaxStart.addEventListener('click', () => {
    oaxacaEngine.start();
    renderOaxacaControls();
    renderLivePreview();
    broadcastState(true);
  });

  btnOaxPause.addEventListener('click', () => {
    oaxacaEngine.togglePause();
    renderOaxacaControls();
    renderLivePreview();
    broadcastState(true);
  });

  btnOaxReset.addEventListener('click', () => {
    oaxacaEngine.reset();
    renderOaxacaControls();
    renderLivePreview();
    broadcastState(true);
  });

  selectBank.addEventListener('change', () => {
    activeBankId = selectBank.value;
    saveActiveBankId(activeBankId);
    resetGame();
    renderAllUi();
  });

  btnNewBank.addEventListener('click', () => {
    const name = window.prompt('Nombre del nuevo banco de preguntas:', `Banco ${banks.length + 1}`);
    if (!name || !name.trim()) {
      return;
    }
    const created: QuestionBank = {
      id: generateId('bank'),
      name: name.trim(),
      questions: [],
      updatedAt: Date.now(),
    };
    banks.push(created);
    activeBankId = created.id;
    saveBanks(banks);
    saveActiveBankId(activeBankId);
    resetGame();
    renderAllUi();
  });

  btnRenameBank.addEventListener('click', () => {
    const bank = getActiveBank();
    const name = window.prompt('Nuevo nombre del banco:', bank.name);
    if (!name || !name.trim()) {
      return;
    }
    bank.name = name.trim();
    bank.updatedAt = Date.now();
    saveBanks(banks);
    renderBankSelector();
    broadcastState(true);
  });

  btnDeleteBank.addEventListener('click', () => {
    if (banks.length <= 1) {
      return;
    }
    const bank = getActiveBank();
    if (!window.confirm(`¿Eliminar el banco "${bank.name}"?`)) {
      return;
    }
    banks = banks.filter((b) => b.id !== bank.id);
    activeBankId = banks[0].id;
    saveBanks(banks);
    saveActiveBankId(activeBankId);
    resetGame();
    renderAllUi();
  });

  btnRestoreBank.addEventListener('click', () => {
    const freshDefault = createDefaultBank();
    const existingIdx = banks.findIndex((b) => b.id === freshDefault.id);
    if (existingIdx >= 0) {
      banks[existingIdx] = freshDefault;
    } else {
      banks.unshift(freshDefault);
    }
    activeBankId = freshDefault.id;
    saveBanks(banks);
    saveActiveBankId(activeBankId);
    resetGame();
    renderAllUi();
  });

  btnNewQuestion.addEventListener('click', () => openQuestionModal());
  btnImport.addEventListener('click', openImportModal);

  questionListEl.addEventListener('click', (ev) => {
    const target = (ev.target as HTMLElement).closest('button[data-action]') as HTMLButtonElement | null;
    if (!target) {
      return;
    }
    const action = target.dataset.action;
    const id = target.dataset.id;
    if (!id) {
      return;
    }
    const bank = getActiveBank();
    const q = bank.questions.find((item) => item.id === id);
    if (!q) {
      return;
    }
    if (action === 'edit') {
      openQuestionModal(q);
    } else if (action === 'delete') {
      bank.questions = bank.questions.filter((item) => item.id !== id);
      bank.updatedAt = Date.now();
      saveBanks(banks);
      if (questionIndex >= bank.questions.length) {
        questionIndex = Math.max(0, bank.questions.length - 1);
      }
      renderAllUi();
      broadcastState(true);
    }
  });

  btnMode2.addEventListener('click', () => {
    draftOptionCount = 2;
    syncQuestionModalMode();
  });

  btnMode3.addEventListener('click', () => {
    draftOptionCount = 3;
    syncQuestionModalMode();
  });

  for (const btn of correctPickButtons) {
    btn.addEventListener('click', () => {
      const idx = Number(btn.dataset.idx);
      if (idx < draftOptionCount) {
        draftCorrectIndex = idx;
        syncQuestionModalMode();
      }
    });
  }

  document.getElementById('btn-close-q-modal')?.addEventListener('click', closeQuestionModal);
  document.getElementById('btn-cancel-q-modal')?.addEventListener('click', closeQuestionModal);

  formQuestion.addEventListener('submit', (ev) => {
    ev.preventDefault();
    const text = qTextInput.value.trim();
    const optA = optInput0.value.trim();
    const optB = optInput1.value.trim();
    const optC = optInput2.value.trim();
    if (!text || !optA || !optB || (draftOptionCount === 3 && !optC)) {
      return;
    }
    const options = draftOptionCount === 2 ? [optA, optB] : [optA, optB, optC];
    const bank = getActiveBank();

    if (editingQuestionId) {
      const idx = bank.questions.findIndex((q) => q.id === editingQuestionId);
      if (idx >= 0) {
        bank.questions[idx] = {
          id: editingQuestionId,
          text,
          options,
          correctIndex: Math.min(draftCorrectIndex, options.length - 1),
          optionCount: draftOptionCount,
        };
      }
    } else {
      bank.questions.push({
        id: generateId('q'),
        text,
        options,
        correctIndex: Math.min(draftCorrectIndex, options.length - 1),
        optionCount: draftOptionCount,
      });
    }

    bank.updatedAt = Date.now();
    saveBanks(banks);
    closeQuestionModal();
    renderAllUi();
    broadcastState(true);
  });

  document.getElementById('btn-close-import-modal')?.addEventListener('click', closeImportModal);
  document.getElementById('btn-cancel-import')?.addEventListener('click', closeImportModal);

  document.getElementById('btn-confirm-import')?.addEventListener('click', () => {
    importErrorEl.classList.add('hidden');
    try {
      const imported = parseImportedQuestions(importTextarea.value);
      const bank = getActiveBank();
      if (importReplaceCheck.checked) {
        bank.questions = imported;
        questionIndex = 0;
      } else {
        bank.questions.push(...imported);
      }
      bank.updatedAt = Date.now();
      saveBanks(banks);
      closeImportModal();
      renderAllUi();
      broadcastState(true);
    } catch (err) {
      importErrorEl.textContent = err instanceof Error ? err.message : 'Error al importar preguntas.';
      importErrorEl.classList.remove('hidden');
    }
  });

  sync.onMessage((msg) => {
    if (msg.type === 'PROJECTOR_READY' || msg.type === 'REQUEST_STATE') {
      projectorConnected = true;
      lastProjectorHeartbeatMs = performance.now();
      renderProjectorStatus();
      broadcastState(true);
    } else if (msg.type === 'projector-heartbeat') {
      const wasDisconnected = !projectorConnected;
      projectorConnected = true;
      lastProjectorHeartbeatMs = performance.now();
      if (wasDisconnected) {
        renderProjectorStatus();
        broadcastState(true);
      }
    } else if (msg.type === 'projector-disconnect') {
      projectorConnected = false;
      lastProjectorHeartbeatMs = 0;
      renderProjectorStatus();
    }
  });

  window.setInterval(() => {
    if (projectorConnected && performance.now() - lastProjectorHeartbeatMs > PROJECTOR_TIMEOUT_MS) {
      projectorConnected = false;
      renderProjectorStatus();
    }
  }, 500);

  function selectHighestHand(hands: TrackedHand[]): TrackedHand | null {
    if (hands.length === 0) {
      return null;
    }
    let best = hands[0];
    for (let i = 1; i < hands.length; i++) {
      if (hands[i].pointer.y < best.pointer.y) {
        best = hands[i];
      }
    }
    return best;
  }

  function simulationTick(): void {
    const nowMs = performance.now();
    const dt = Math.min(0.15, Math.max(0, (nowMs - lastFrameMs) / 1000));
    lastFrameMs = nowMs;

    const currentQ = getCurrentQuestion() ?? getActiveBank().questions[0] ?? null;
    const optionCount: OptionCount = currentQ ? currentQ.optionCount : 3;

    if (cameraActive && tracker.isReady) {
      lastHands = tracker.detect(videoEl, nowMs);
    } else {
      lastHands = [];
    }

    if (activeMode === 'quiz') {
      const highestHand = cameraActive ? selectHighestHand(lastHands) : null;
      activeHandSlot = highestHand ? highestHand.slot : null;
      const activePointer = cameraActive
        ? highestHand
          ? highestHand.pointer
          : null
        : mouseSimulation
          ? mousePointer
          : null;
      const detectedZone = activePointer
        ? Math.min(optionCount - 1, Math.max(0, Math.floor(activePointer.x * optionCount)))
        : null;

      if (phase === 'playing') {
        timeLeftSec -= dt;
        if (timeLeftSec <= 0) {
          timeLeftSec = 0;
          resolveAnswer(null, true);
        } else {
          if (detectedZone === null) {
            if (activeZone !== null) {
              if (lostZoneSinceMs === null) {
                lostZoneSinceMs = nowMs;
              } else if (nowMs - lostZoneSinceMs >= DWELL_GRACE_MS) {
                activeZone = null;
                dwellElapsed = 0;
                lastTickStage = -1;
                lostZoneSinceMs = null;
              }
            }
          } else {
            lostZoneSinceMs = null;
            if (detectedZone !== activeZone) {
              activeZone = detectedZone;
              dwellElapsed = 0;
              lastTickStage = 0;
              sound.playTick(0);
            } else {
              dwellElapsed += dt;
              const progress = settings.dwellTimeSec > 0 ? dwellElapsed / settings.dwellTimeSec : 1;
              if (progress >= 0.66 && lastTickStage < 2) {
                sound.playTick(2);
                lastTickStage = 2;
              } else if (progress >= 0.33 && lastTickStage < 1) {
                sound.playTick(1);
                lastTickStage = 1;
              }
              if (dwellElapsed >= settings.dwellTimeSec) {
                resolveAnswer(activeZone, false);
              }
            }
          }
          broadcastState(true);
        }
      } else {
        activeZone = detectedZone;
        dwellElapsed = 0;
        lostZoneSinceMs = null;
      }
    } else {
      activeHandSlot = null;
      activeZone = null;
      dwellElapsed = 0;
      lostZoneSinceMs = null;

      const pointers: OaxacaPointer[] = cameraActive
        ? lastHands.map((h) => ({ slot: h.slot, x: h.pointer.x, y: h.pointer.y }))
        : mouseSimulation && mousePointer
          ? [{ slot: 0, x: mousePointer.x, y: mousePointer.y }]
          : [];
      const phaseChanged = oaxacaEngine.step(dt, pointers);
      if (phaseChanged) {
        renderOaxacaControls();
      }
      broadcastState(true);
    }
  }

  function renderLoop(): void {
    const currentQ = getCurrentQuestion() ?? getActiveBank().questions[0] ?? null;
    const optionCount: OptionCount = currentQ ? currentQ.optionCount : 3;
    const optionLabels = currentQ ? currentQ.options : ['Opción A', 'Opción B', 'Opción C'];
    const dwellProgress =
      activeMode === 'quiz' && phase === 'playing' && settings.dwellTimeSec > 0
        ? Math.min(1, dwellElapsed / settings.dwellTimeSec)
        : 0;

    renderHandsCountChip();
    renderLivePreview();

    renderTrackerCanvas(ctx, {
      mode: activeMode,
      video: videoEl,
      hasCamera: cameraActive,
      mouseSimulation,
      optionCount,
      optionLabels,
      activeZone,
      dwellProgress,
      hands: cameraActive ? tracker.getLastResult() : [],
      activeHandSlot,
      mousePointer,
      oaxacaState: oaxacaEngine.getState(),
    });

    window.requestAnimationFrame(renderLoop);
  }

  const tickerWorker = new Worker(new URL('../tickerWorker.ts', import.meta.url), { type: 'module' });
  tickerWorker.addEventListener('message', (event: MessageEvent<{ type?: string }>) => {
    if (event.data?.type === 'tick') {
      simulationTick();
    }
  });

  const cleanupWorker = () => {
    tickerWorker.postMessage({ type: 'stop' });
    tickerWorker.terminate();
  };
  window.addEventListener('pagehide', cleanupWorker);
  window.addEventListener('beforeunload', cleanupWorker);

  renderAllUi();
  broadcastState(true);
  window.requestAnimationFrame(renderLoop);
}

function escapeHtml(text: string): string {
  return text
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}
