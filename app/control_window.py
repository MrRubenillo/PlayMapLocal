import math
import time

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QGuiApplication,
    QImage,
    QLinearGradient,
    QPainter,
    QPen,
    QScreen,
)
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from app.audio import SoundEngine
from app.models import (
    LETTERS,
    OAXACA_BAD_ITEMS,
    OAXACA_GOOD_ITEMS,
    FeedbackResult,
    GameMode,
    GamePhase,
    GameState,
    NormalizedPoint,
    OaxacaPointer,
    OaxacaState,
    OptionCount,
    Question,
    QuestionBank,
    TrackedHand,
)
from app.oaxaca_engine import OaxacaGameEngine, paint_oaxaca_scene
from app.projector_window import ProjectorWindow
from app.questions_dialog import QuestionsDialog
from app.sprites import get_sprite_pixmap
from app.storage import load_banks_state, load_settings, save_banks_state, save_settings
from app.vision import CameraDevice, VisionWorker, list_cameras

DWELL_GRACE_MS = 250.0
START_DWELL_SEC = 1.5

HAND_CONNECTIONS: tuple[tuple[int, int], ...] = (
    (0, 1), (1, 2), (2, 3), (3, 4),
    (0, 5), (5, 6), (6, 7), (7, 8),
    (5, 9), (9, 10), (10, 11), (11, 12),
    (9, 13), (13, 14), (14, 15), (15, 16),
    (13, 17), (0, 17), (17, 18), (18, 19), (19, 20),
)

ZONE_PALETTE = (
    ("#38bdf8", QColor(56, 189, 248, 22), QColor(56, 189, 248, 52), QColor(56, 189, 248, 105)),
    ("#f5b82e", QColor(245, 184, 46, 22), QColor(245, 184, 46, 52), QColor(245, 184, 46, 105)),
    ("#34d399", QColor(52, 211, 153, 22), QColor(52, 211, 153, 52), QColor(52, 211, 153, 105)),
)

HAND_PALETTE = (
    ("#f5b82e", "#fde68a", "M1"),
    ("#38bdf8", "#bae6fd", "M2"),
)


class CameraStageWidget(QWidget):
    mouse_moved = Signal(object)
    mouse_left = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setMouseTracking(True)
        self.setMinimumSize(560, 315)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self._mode: GameMode = "quiz"
        self._frame: QImage | None = None
        self._has_camera = False
        self._mouse_sim = False
        self._option_count: OptionCount = 3
        self._option_labels: list[str] = ["Opción A", "Opción B", "Opción C"]
        self._active_zone: int | None = None
        self._dwell_progress = 0.0
        self._hands: list[TrackedHand] = []
        self._active_hand_slot: int | None = None
        self._mouse_pointer: NormalizedPoint | None = None
        self._oaxaca_state: OaxacaState | None = None
        self._stage_rect = QRectF()

    def set_frame(self, image: QImage | None) -> None:
        self._frame = image
        self.update()

    def update_overlay(
        self,
        mode: GameMode,
        has_camera: bool,
        mouse_sim: bool,
        option_count: OptionCount,
        option_labels: list[str],
        active_zone: int | None,
        dwell_progress: float,
        hands: list[TrackedHand],
        active_hand_slot: int | None,
        mouse_pointer: NormalizedPoint | None,
        oaxaca_state: OaxacaState,
    ) -> None:
        self._mode = mode
        self._has_camera = has_camera
        self._mouse_sim = mouse_sim
        self._option_count = option_count
        self._option_labels = option_labels
        self._active_zone = active_zone
        self._dwell_progress = dwell_progress
        self._hands = hands
        self._active_hand_slot = active_hand_slot
        self._mouse_pointer = mouse_pointer
        self._oaxaca_state = oaxaca_state
        self.setCursor(Qt.CursorShape.CrossCursor if mouse_sim else Qt.CursorShape.ArrowCursor)
        self.update()

    def _compute_stage_rect(self) -> QRectF:
        w = float(self.width())
        h = float(self.height())
        if w <= 1.0 or h <= 1.0:
            return QRectF()
        target = 16.0 / 9.0
        sw = w
        sh = w / target
        if sh > h:
            sh = h
            sw = h * target
        return QRectF((w - sw) / 2.0, (h - sh) / 2.0, sw, sh)

    def mouseMoveEvent(self, event) -> None:
        if not self._mouse_sim or self._has_camera:
            return
        rect = self._stage_rect if not self._stage_rect.isEmpty() else self._compute_stage_rect()
        if rect.width() <= 0 or rect.height() <= 0:
            return
        pos = event.position()
        nx = max(0.0, min(1.0, (pos.x() - rect.x()) / rect.width()))
        ny = max(0.0, min(1.0, (pos.y() - rect.y()) / rect.height()))
        self.mouse_moved.emit(NormalizedPoint(x=nx, y=ny))

    def leaveEvent(self, event) -> None:
        super().leaveEvent(event)
        self.mouse_left.emit()

    def _draw_grid(self, painter: QPainter, rect: QRectF) -> None:
        grad = QLinearGradient(rect.x(), rect.y(), rect.x(), rect.bottom())
        grad.setColorAt(0.0, QColor("#0d1424"))
        grad.setColorAt(1.0, QColor("#141d31"))
        painter.fillRect(rect, grad)
        painter.setPen(QPen(QColor(255, 255, 255, 12), 1.0))
        step = 44.0
        x = rect.x() + step
        while x < rect.right():
            painter.drawLine(QPointF(x, rect.y()), QPointF(x, rect.bottom()))
            x += step
        y = rect.y() + step
        while y < rect.bottom():
            painter.drawLine(QPointF(rect.x(), y), QPointF(rect.right(), y))
            y += step

        msg = (
            "Modo simulación activo: mueve el cursor para atrapar objetos"
            if self._mouse_sim and self._mode == "oaxaca"
            else "Modo simulación activo: mueve el cursor sobre una zona"
            if self._mouse_sim
            else "Activa la cámara (hasta 2 manos) o el modo simulación con mouse"
        )
        font = QFont()
        font.setPixelSize(14)
        font.setWeight(QFont.Weight.DemiBold)
        painter.setFont(font)
        painter.setPen(QColor("#94a3b8"))
        painter.drawText(rect.adjusted(24.0, 0.0, -24.0, 0.0), Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, msg)

    def _draw_zones(self, painter: QPainter, rect: QRectF) -> None:
        count = max(2, min(3, self._option_count))
        zw = rect.width() / count
        for i in range(count):
            stroke_hex, fill_idle, fill_active, bar_color = ZONE_PALETTE[i]
            stroke = QColor(stroke_hex)
            zx = rect.x() + i * zw
            zr = QRectF(zx, rect.y(), zw, rect.height())
            is_active = self._active_zone == i

            painter.fillRect(zr, fill_active if is_active else fill_idle)
            if is_active and self._dwell_progress > 0.0:
                clamped = max(0.0, min(1.0, self._dwell_progress))
                fh = zr.height() * clamped * 0.24
                painter.fillRect(QRectF(zx, zr.bottom() - fh, zw, fh), bar_color)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(stroke)
                painter.drawRoundedRect(QRectF(zx + 8.0, zr.bottom() - 10.0, (zw - 16.0) * clamped, 5.0), 2.5, 2.5)

            if i > 0:
                painter.setPen(QPen(QColor(255, 255, 255, 42), 1.4))
                painter.drawLine(QPointF(zx, rect.y()), QPointF(zx, rect.bottom()))

            if is_active:
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.setPen(QPen(stroke, 3.0))
                painter.drawRect(zr.adjusted(1.5, 1.5, -1.5, -1.5))

            bs = 34.0
            br = QRectF(zx + 12.0, rect.y() + 12.0, bs, bs)
            painter.setBrush(stroke if is_active else QColor("#1a253d"))
            painter.setPen(QPen(stroke if is_active else QColor(255, 255, 255, 42), 1.4))
            painter.drawRoundedRect(br, 9.0, 9.0)
            lf = QFont()
            lf.setPixelSize(16)
            lf.setWeight(QFont.Weight.ExtraBold)
            painter.setFont(lf)
            painter.setPen(QColor("#0d1424") if is_active else QColor("#f1f5f9"))
            painter.drawText(br, Qt.AlignmentFlag.AlignCenter, LETTERS[i])

            raw_label = self._option_labels[i] if i < len(self._option_labels) else f"Opción {LETTERS[i]}"
            max_len = 24 if count == 2 else 16
            label = f"{raw_label[:max_len - 1]}…" if len(raw_label) > max_len else raw_label
            pill_r = QRectF(br.right() + 8.0, br.y() + 2.0, max(40.0, zw - bs - 32.0), 30.0)
            painter.setBrush(QColor(13, 20, 36, 205))
            painter.setPen(QPen(QColor(255, 255, 255, 28), 1.0))
            painter.drawRoundedRect(pill_r, 8.0, 8.0)
            pf = QFont()
            pf.setPixelSize(12)
            pf.setWeight(QFont.Weight.DemiBold)
            painter.setFont(pf)
            painter.setPen(QColor("#f1f5f9"))
            painter.drawText(pill_r.adjusted(10.0, 0.0, -8.0, 0.0), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, label)

    def _draw_hand(self, painter: QPainter, rect: QRectF, hand: TrackedHand) -> None:
        skel_hex, tip_hex, _ = HAND_PALETTE[hand.slot % len(HAND_PALETTE)]
        painter.setPen(QPen(QColor(skel_hex), 2.4))
        for start, end in HAND_CONNECTIONS:
            if start < len(hand.landmarks) and end < len(hand.landmarks):
                a = hand.landmarks[start]
                b = hand.landmarks[end]
                painter.drawLine(
                    QPointF(rect.x() + a.x * rect.width(), rect.y() + a.y * rect.height()),
                    QPointF(rect.x() + b.x * rect.width(), rect.y() + b.y * rect.height()),
                )
        painter.setPen(Qt.PenStyle.NoPen)
        for i, lm in enumerate(hand.landmarks):
            is_tip = i in (4, 8, 12, 16, 20)
            painter.setBrush(QColor(tip_hex) if is_tip else QColor("#f1f5f9"))
            r = 4.5 if is_tip else 3.0
            painter.drawEllipse(QPointF(rect.x() + lm.x * rect.width(), rect.y() + lm.y * rect.height()), r, r)

    def _draw_pointer(
        self,
        painter: QPainter,
        rect: QRectF,
        pointer: NormalizedPoint,
        color_hex: str,
        dwell: float,
        is_primary: bool,
        label: str | None,
    ) -> None:
        px = rect.x() + pointer.x * rect.width()
        py = rect.y() + pointer.y * rect.height()
        radius = 22.0 if is_primary else 16.0
        color = QColor(color_hex)

        painter.setBrush(QColor(13, 20, 36, 120 if is_primary else 80))
        painter.setPen(QPen(QColor(241, 245, 249, 120) if is_primary else color, 2.2))
        painter.drawEllipse(QPointF(px, py), radius, radius)

        if is_primary and dwell > 0.0:
            arc_rect = QRectF(px - radius, py - radius, radius * 2.0, radius * 2.0)
            painter.setPen(QPen(color, 4.2))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawArc(arc_rect, 90 * 16, -int(round(360 * 16 * min(1.0, dwell))))

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(color)
        painter.drawEllipse(QPointF(px, py), 6.0 if is_primary else 4.0, 6.0 if is_primary else 4.0)

        if label:
            f = QFont()
            f.setPixelSize(11)
            f.setWeight(QFont.Weight.Bold)
            painter.setFont(f)
            painter.setPen(QColor("#f1f5f9"))
            painter.drawText(
                QRectF(px - 30.0, py - radius - 22.0, 60.0, 18.0),
                Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignBottom,
                label,
            )

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        outer = QRectF(self.rect())
        painter.fillRect(outer, QColor("#070c16"))

        rect = self._compute_stage_rect()
        self._stage_rect = rect
        if rect.isEmpty():
            painter.end()
            return

        painter.setClipRect(rect)
        if self._has_camera and self._frame is not None and not self._frame.isNull():
            painter.fillRect(rect, QColor("#0d1424"))
            fw = float(self._frame.width())
            fh = float(self._frame.height())
            if fw > 0.0 and fh > 0.0:
                scale = min(rect.width() / fw, rect.height() / fh)
                dw = fw * scale
                dh = fh * scale
                dx = rect.x() + (rect.width() - dw) / 2.0
                dy = rect.y() + (rect.height() - dh) / 2.0
                painter.drawImage(QRectF(dx, dy, dw, dh), self._frame)
        else:
            self._draw_grid(painter, rect)

        if self._mode == "quiz":
            self._draw_zones(painter, rect)
            for hand in self._hands:
                self._draw_hand(painter, rect, hand)
                is_primary = hand.slot == self._active_hand_slot
                skel_hex, _, label = HAND_PALETTE[hand.slot % len(HAND_PALETTE)]
                if is_primary and self._active_zone is not None and 0 <= self._active_zone < len(ZONE_PALETTE):
                    reticle_color = ZONE_PALETTE[self._active_zone][0]
                else:
                    reticle_color = skel_hex
                self._draw_pointer(
                    painter,
                    rect,
                    hand.pointer,
                    reticle_color,
                    self._dwell_progress if is_primary else 0.0,
                    is_primary,
                    f"{label} ★" if is_primary else label,
                )
            if not self._has_camera and self._mouse_sim and self._mouse_pointer is not None:
                reticle_color = (
                    ZONE_PALETTE[self._active_zone][0]
                    if self._active_zone is not None and 0 <= self._active_zone < len(ZONE_PALETTE)
                    else "#f5b82e"
                )
                self._draw_pointer(painter, rect, self._mouse_pointer, reticle_color, self._dwell_progress, True, None)
        else:
            if self._oaxaca_state is not None:
                paint_oaxaca_scene(painter, rect, self._oaxaca_state, draw_background=False, draw_pointers=False)
            for hand in self._hands:
                self._draw_hand(painter, rect, hand)
                skel_hex, _, label = HAND_PALETTE[hand.slot % len(HAND_PALETTE)]
                self._draw_pointer(painter, rect, hand.pointer, skel_hex, 0.0, True, label)
            if not self._has_camera and self._mouse_sim and self._mouse_pointer is not None:
                self._draw_pointer(painter, rect, self._mouse_pointer, "#f5b82e", 0.0, True, "M1")

        painter.setClipping(False)
        painter.setPen(QPen(QColor(255, 255, 255, 22), 1.0))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(rect)
        painter.end()


class ControlWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("rootWindow")
        self.setWindowTitle("PlayMap Local — Control")
        self.resize(1320, 780)

        self._banks, self._active_bank_id = load_banks_state()
        self._quiz_settings, self._oaxaca_settings = load_settings()

        self._sound = SoundEngine()
        self._sound.set_enabled(self._quiz_settings.sound_enabled)

        self._mode: GameMode = "quiz"
        self._phase: GamePhase = "idle"
        self._question_index = 0
        self._score = 0
        self._correct_count = 0
        self._time_left_sec = float(self._quiz_settings.question_time_sec)
        self._active_zone: int | None = None
        self._dwell_elapsed = 0.0
        self._lost_zone_since: float | None = None
        self._last_tick_stage = -1
        self._feedback: FeedbackResult | None = None

        self._feedback_timer = QTimer(self)
        self._feedback_timer.setSingleShot(True)
        self._feedback_timer.timeout.connect(self._advance_question)

        self._oaxaca = OaxacaGameEngine(
            self._oaxaca_settings,
            on_good_catch=self._sound.play_correct,
            on_bad_catch=self._sound.play_incorrect,
            on_finish=self._sound.play_finish,
        )

        self._projector = ProjectorWindow()
        self._projector.visibility_changed.connect(self._on_projector_visibility)
        self._projector.start_requested.connect(self._on_projector_start)
        self._projector.space_pressed.connect(self._on_projector_space)
        self._projector.next_question_requested.connect(self._on_projector_next)
        self._projector.reset_requested.connect(self._on_projector_reset)
        self._projector_open = False

        self._vision: VisionWorker | None = None
        self._camera_active = False
        self._auto_camera_fallback = False
        self._mouse_sim = False
        self._mouse_pointer: NormalizedPoint | None = None
        self._last_hands: list[TrackedHand] = []
        self._active_hand_slot: int | None = None
        self._start_dwell_elapsed = 0.0
        self._model_status = "Modelo listo al activar cámara"
        self._last_tick_mono = time.monotonic()

        self._build_ui()
        self._refresh_cameras()
        self._refresh_screens()
        app = QGuiApplication.instance()
        if app is not None:
            app.screenAdded.connect(lambda _s: self._refresh_screens())
            app.screenRemoved.connect(lambda _s: self._refresh_screens())

        self._render_all_ui()
        self._push_state()

        self._tick_timer = QTimer(self)
        self._tick_timer.timeout.connect(self._simulation_tick)
        self._tick_timer.start(16)

    def _build_ui(self) -> None:
        central = QWidget()
        central.setObjectName("rootWindow")
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(16, 16, 16, 16)
        main_layout.setSpacing(14)

        topbar = QFrame()
        topbar.setProperty("role", "topbar")
        tb = QHBoxLayout(topbar)
        tb.setContentsMargins(12, 10, 12, 10)
        tb.setSpacing(8)

        badge = QLabel("PM")
        badge.setProperty("role", "brandBadge")
        badge.setFixedSize(34, 34)
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        brand_col = QVBoxLayout()
        brand_col.setSpacing(0)
        b_title = QLabel("PlayMap Local")
        b_title.setProperty("role", "brandTitle")
        b_title.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        b_sub = QLabel("Control offline")
        b_sub.setProperty("role", "subtitle")
        b_sub.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        brand_col.addWidget(b_title)
        brand_col.addWidget(b_sub)
        tb.addWidget(badge)
        tb.addLayout(brand_col)
        tb.addSpacing(4)

        switcher = QFrame()
        switcher.setProperty("role", "modeSwitcher")
        switcher.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        sw = QHBoxLayout(switcher)
        sw.setContentsMargins(4, 4, 4, 4)
        sw.setSpacing(4)
        self._btn_mode_quiz = QPushButton("Cuestionario")
        self._btn_mode_quiz.setCheckable(True)
        self._btn_mode_quiz.setProperty("variant", "modeBtn")
        self._btn_mode_quiz.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self._btn_mode_quiz.setMinimumWidth(self._btn_mode_quiz.sizeHint().width() + 14)
        self._btn_mode_quiz.clicked.connect(lambda: self._switch_mode("quiz"))
        self._btn_mode_oax = QPushButton("Atrapa lo de Oaxaca")
        self._btn_mode_oax.setCheckable(True)
        self._btn_mode_oax.setProperty("variant", "modeBtn")
        self._btn_mode_oax.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self._btn_mode_oax.setMinimumWidth(self._btn_mode_oax.sizeHint().width() + 18)
        self._btn_mode_oax.clicked.connect(lambda: self._switch_mode("oaxaca"))
        sw.addWidget(self._btn_mode_quiz)
        sw.addWidget(self._btn_mode_oax)
        tb.addWidget(switcher)

        tb.addStretch(1)

        self._proj_status = QLabel("Proyector desconectado")
        self._proj_status.setProperty("role", "statusOffline")
        self._proj_status.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self._proj_status.setMinimumWidth(self._proj_status.sizeHint().width() + 16)
        tb.addWidget(self._proj_status)

        self._screen_combo = QComboBox()
        self._screen_combo.setMinimumWidth(120)
        self._screen_combo.setMaximumWidth(210)
        self._screen_combo.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        self._screen_combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self._screen_combo.setMinimumContentsLength(10)
        self._screen_combo.setToolTip("Monitor de salida para el proyector")
        tb.addWidget(self._screen_combo)

        self._btn_sound = QPushButton("Sonido: ON")
        self._btn_sound.setProperty("variant", "secondary")
        self._btn_sound.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self._btn_sound.setMinimumWidth(self._btn_sound.sizeHint().width() + 12)
        self._btn_sound.clicked.connect(self._toggle_sound)
        tb.addWidget(self._btn_sound)

        self._btn_projector = QPushButton("Abrir proyector")
        self._btn_projector.setProperty("variant", "accent")
        self._btn_projector.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self._btn_projector.setMinimumWidth(self._btn_projector.sizeHint().width() + 16)
        self._btn_projector.clicked.connect(self._toggle_projector)
        tb.addWidget(self._btn_projector)

        main_layout.addWidget(topbar)

        body = QHBoxLayout()
        body.setSpacing(14)

        stage_panel = QFrame()
        stage_panel.setProperty("role", "panel")
        sp = QVBoxLayout(stage_panel)
        sp.setContentsMargins(16, 14, 16, 14)
        sp.setSpacing(10)

        stage_hdr = QHBoxLayout()
        self._stage_title = QLabel("Vista de Cámara — Cuestionario")
        self._stage_title.setProperty("role", "sectionTitle")
        self._hands_chip = QLabel("0 manos")
        self._hands_chip.setProperty("role", "chip")
        self._model_chip = QLabel(self._model_status)
        self._model_chip.setProperty("role", "chipMuted")
        stage_hdr.addWidget(self._stage_title)
        stage_hdr.addStretch(1)
        stage_hdr.addWidget(self._hands_chip)
        stage_hdr.addWidget(self._model_chip)
        sp.addLayout(stage_hdr)

        self._stage = CameraStageWidget()
        self._stage.mouse_moved.connect(self._on_mouse_moved)
        self._stage.mouse_left.connect(self._on_mouse_left)
        sp.addWidget(self._stage, 1)

        toolbar = QHBoxLayout()
        toolbar.setSpacing(8)
        self._btn_camera = QPushButton("Activar cámara")
        self._btn_camera.setProperty("variant", "secondary")
        self._btn_camera.clicked.connect(self._toggle_camera)
        self._camera_combo = QComboBox()
        self._camera_combo.setMinimumWidth(210)
        self._camera_combo.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._camera_combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self._camera_combo.setMinimumContentsLength(14)
        self._camera_combo.setToolTip("Selecciona la cámara de entrada")
        self._camera_combo.currentIndexChanged.connect(self._on_camera_selection_changed)
        self._btn_refresh_cameras = QPushButton("↻")
        self._btn_refresh_cameras.setProperty("variant", "secondary")
        self._btn_refresh_cameras.setFixedWidth(36)
        self._btn_refresh_cameras.setToolTip("Actualizar lista de cámaras")
        self._btn_refresh_cameras.clicked.connect(self._refresh_cameras)
        self._btn_mouse_sim = QPushButton("Simulación con mouse: OFF")
        self._btn_mouse_sim.setProperty("variant", "secondary")
        self._btn_mouse_sim.clicked.connect(self._toggle_mouse_sim)
        toolbar.addWidget(self._btn_camera)
        toolbar.addWidget(self._camera_combo, 1)
        toolbar.addWidget(self._btn_refresh_cameras)
        toolbar.addWidget(self._btn_mouse_sim)
        sp.addLayout(toolbar)

        self._realsense_bar = QWidget()
        rs_layout = QHBoxLayout(self._realsense_bar)
        rs_layout.setContentsMargins(2, 0, 2, 0)
        rs_layout.setSpacing(12)
        self._chk_depth_filter = QCheckBox("Filtro profundidad")
        self._chk_depth_filter.setChecked(True)
        self._chk_depth_filter.toggled.connect(self._on_depth_filter_changed)
        lbl_depth = QLabel("Distancia máx (m)")
        lbl_depth.setProperty("role", "muted")
        self._spin_max_depth = QDoubleSpinBox()
        self._spin_max_depth.setRange(0.8, 4.0)
        self._spin_max_depth.setSingleStep(0.1)
        self._spin_max_depth.setDecimals(1)
        self._spin_max_depth.setValue(2.2)
        self._spin_max_depth.valueChanged.connect(self._on_depth_filter_changed)
        rs_layout.addWidget(self._chk_depth_filter)
        rs_layout.addWidget(lbl_depth)
        rs_layout.addWidget(self._spin_max_depth)
        rs_layout.addStretch(1)
        self._realsense_bar.setVisible(False)
        sp.addWidget(self._realsense_bar)

        preview_card = QFrame()
        preview_card.setProperty("role", "card")
        pc = QVBoxLayout(preview_card)
        pc.setContentsMargins(14, 10, 14, 10)
        pc.setSpacing(4)
        self._preview_stats = QLabel("")
        self._preview_stats.setStyleSheet("color: #cbd5e1; font-size: 12px;")
        self._preview_stats.setWordWrap(True)
        self._preview_question = QLabel("")
        self._preview_question.setStyleSheet("color: #f1f5f9; font-size: 13px; font-weight: 600;")
        self._preview_question.setWordWrap(True)
        pc.addWidget(self._preview_stats)
        pc.addWidget(self._preview_question)
        sp.addWidget(preview_card)

        body.addWidget(stage_panel, 3)

        dock_panel = QFrame()
        dock_panel.setProperty("role", "panel")
        dock_panel.setFixedWidth(360)
        dp = QVBoxLayout(dock_panel)
        dp.setContentsMargins(16, 14, 16, 14)
        dp.setSpacing(10)

        self._dock_stack = QStackedWidget()
        self._dock_stack.addWidget(self._build_quiz_dock())
        self._dock_stack.addWidget(self._build_oaxaca_dock())
        dp.addWidget(self._dock_stack)

        body.addWidget(dock_panel, 0)
        main_layout.addLayout(body, 1)

    def _build_quiz_dock(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        hdr = QHBoxLayout()
        t = QLabel("Controles de Partida")
        t.setProperty("role", "sectionTitle")
        self._quiz_phase_chip = QLabel("En espera")
        self._quiz_phase_chip.setProperty("role", "chip")
        hdr.addWidget(t)
        hdr.addStretch(1)
        hdr.addWidget(self._quiz_phase_chip)
        layout.addLayout(hdr)

        play_grid = QGridLayout()
        play_grid.setSpacing(8)
        self._btn_start = QPushButton("Iniciar")
        self._btn_start.setProperty("variant", "accent")
        self._btn_start.clicked.connect(self._start_quiz)
        self._btn_pause = QPushButton("Pausar")
        self._btn_pause.setProperty("variant", "secondary")
        self._btn_pause.clicked.connect(self._toggle_pause_quiz)
        self._btn_next = QPushButton("Siguiente")
        self._btn_next.setProperty("variant", "secondary")
        self._btn_next.clicked.connect(self._advance_question)
        self._btn_reset = QPushButton("Reiniciar")
        self._btn_reset.setProperty("variant", "danger")
        self._btn_reset.clicked.connect(self._reset_quiz)
        play_grid.addWidget(self._btn_start, 0, 0)
        play_grid.addWidget(self._btn_pause, 0, 1)
        play_grid.addWidget(self._btn_next, 1, 0)
        play_grid.addWidget(self._btn_reset, 1, 1)
        layout.addLayout(play_grid)

        cfg_card = QFrame()
        cfg_card.setProperty("role", "card")
        cfg = QVBoxLayout(cfg_card)
        cfg.setContentsMargins(12, 12, 12, 12)
        cfg.setSpacing(10)

        r1 = QHBoxLayout()
        r1.addWidget(QLabel("Tiempo por pregunta (s)"))
        r1.addStretch(1)
        self._spin_q_time = QSpinBox()
        self._spin_q_time.setRange(5, 120)
        self._spin_q_time.setValue(self._quiz_settings.question_time_sec)
        self._spin_q_time.valueChanged.connect(self._on_quiz_time_changed)
        r1.addWidget(self._spin_q_time)
        cfg.addLayout(r1)

        r2 = QHBoxLayout()
        r2.addWidget(QLabel("Dwell-time (s)"))
        r2.addStretch(1)
        self._spin_dwell = QDoubleSpinBox()
        self._spin_dwell.setRange(0.4, 5.0)
        self._spin_dwell.setSingleStep(0.1)
        self._spin_dwell.setDecimals(1)
        self._spin_dwell.setValue(self._quiz_settings.dwell_time_sec)
        self._spin_dwell.valueChanged.connect(self._on_dwell_changed)
        r2.addWidget(self._spin_dwell)
        cfg.addLayout(r2)
        layout.addWidget(cfg_card)

        bank_card = QFrame()
        bank_card.setProperty("role", "card")
        bc = QVBoxLayout(bank_card)
        bc.setContentsMargins(12, 12, 12, 12)
        bc.setSpacing(6)
        lbl = QLabel("Banco activo")
        lbl.setProperty("role", "subtitle")
        self._bank_name_lbl = QLabel("—")
        self._bank_name_lbl.setProperty("role", "cardTitle")
        self._bank_name_lbl.setWordWrap(True)
        self._bank_count_lbl = QLabel("0 preguntas")
        self._bank_count_lbl.setProperty("role", "muted")
        self._btn_manage_questions = QPushButton("Gestionar preguntas (0)")
        self._btn_manage_questions.setProperty("variant", "secondary")
        self._btn_manage_questions.clicked.connect(self._open_questions_dialog)
        bc.addWidget(lbl)
        bc.addWidget(self._bank_name_lbl)
        bc.addWidget(self._bank_count_lbl)
        bc.addSpacing(4)
        bc.addWidget(self._btn_manage_questions)
        layout.addWidget(bank_card)

        note = QLabel("Si hay 2 manos visibles, la mano más alta en pantalla selecciona la respuesta.")
        note.setProperty("role", "muted")
        note.setWordWrap(True)
        layout.addWidget(note)
        layout.addStretch(1)
        return page

    def _build_oaxaca_dock(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        hdr = QHBoxLayout()
        t = QLabel("Atrapa lo de Oaxaca")
        t.setProperty("role", "sectionTitle")
        self._oax_phase_chip = QLabel("En espera")
        self._oax_phase_chip.setProperty("role", "chip")
        hdr.addWidget(t)
        hdr.addStretch(1)
        hdr.addWidget(self._oax_phase_chip)
        layout.addLayout(hdr)

        play_row = QHBoxLayout()
        play_row.setSpacing(8)
        self._btn_oax_start = QPushButton("Iniciar")
        self._btn_oax_start.setProperty("variant", "accent")
        self._btn_oax_start.clicked.connect(self._start_oaxaca)
        self._btn_oax_pause = QPushButton("Pausar")
        self._btn_oax_pause.setProperty("variant", "secondary")
        self._btn_oax_pause.clicked.connect(self._toggle_pause_oaxaca)
        self._btn_oax_reset = QPushButton("Reiniciar")
        self._btn_oax_reset.setProperty("variant", "danger")
        self._btn_oax_reset.clicked.connect(self._reset_oaxaca)
        play_row.addWidget(self._btn_oax_start)
        play_row.addWidget(self._btn_oax_pause)
        play_row.addWidget(self._btn_oax_reset)
        layout.addLayout(play_row)

        cfg_card = QFrame()
        cfg_card.setProperty("role", "card")
        cfg = QVBoxLayout(cfg_card)
        cfg.setContentsMargins(12, 12, 12, 12)
        cfg.setSpacing(10)

        r1 = QHBoxLayout()
        r1.addWidget(QLabel("Duración (s)"))
        r1.addStretch(1)
        b45 = QPushButton("45s")
        b45.setProperty("variant", "mini")
        b45.clicked.connect(lambda: self._spin_oax_dur.setValue(45))
        b60 = QPushButton("60s")
        b60.setProperty("variant", "mini")
        b60.clicked.connect(lambda: self._spin_oax_dur.setValue(60))
        self._spin_oax_dur = QSpinBox()
        self._spin_oax_dur.setRange(15, 180)
        self._spin_oax_dur.setSingleStep(5)
        self._spin_oax_dur.setValue(self._oaxaca_settings.duration_sec)
        self._spin_oax_dur.valueChanged.connect(self._on_oax_dur_changed)
        r1.addWidget(b45)
        r1.addWidget(b60)
        r1.addWidget(self._spin_oax_dur)
        cfg.addLayout(r1)

        r2 = QHBoxLayout()
        r2.addWidget(QLabel("Velocidad"))
        r2.addStretch(1)
        self._combo_oax_speed = QComboBox()
        self._combo_oax_speed.addItem("Lento", "slow")
        self._combo_oax_speed.addItem("Normal", "normal")
        self._combo_oax_speed.addItem("Rápido", "fast")
        idx = self._combo_oax_speed.findData(self._oaxaca_settings.speed)
        if idx >= 0:
            self._combo_oax_speed.setCurrentIndex(idx)
        self._combo_oax_speed.currentIndexChanged.connect(self._on_oax_speed_changed)
        r2.addWidget(self._combo_oax_speed)
        cfg.addLayout(r2)
        layout.addWidget(cfg_card)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.viewport().setAutoFillBackground(False)
        scroll.viewport().setStyleSheet("background-color: transparent;")
        cat_widget = QWidget()
        cat_widget.setProperty("role", "scrollContent")
        cat_widget.setAutoFillBackground(False)
        cat_layout = QVBoxLayout(cat_widget)
        cat_layout.setContentsMargins(0, 0, 4, 0)
        cat_layout.setSpacing(10)

        good_lbl = QLabel("Buenos (+10 pts y combo)")
        good_lbl.setProperty("role", "goodHeading")
        cat_layout.addWidget(good_lbl)
        cat_layout.addWidget(self._build_catalog_grid(OAXACA_GOOD_ITEMS, True))

        bad_lbl = QLabel("Evitar (-10 pts)")
        bad_lbl.setProperty("role", "badHeading")
        cat_layout.addWidget(bad_lbl)
        cat_layout.addWidget(self._build_catalog_grid(OAXACA_BAD_ITEMS, False))
        cat_layout.addStretch(1)

        scroll.setWidget(cat_widget)
        layout.addWidget(scroll, 1)
        return page

    def _build_catalog_grid(self, entries, is_good: bool) -> QWidget:
        container = QWidget()
        grid = QGridLayout(container)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(6)
        cols = 2
        for i, entry in enumerate(entries):
            chip = QFrame()
            chip.setProperty("role", "catalogChipGood" if is_good else "catalogChipBad")
            cl = QHBoxLayout(chip)
            cl.setContentsMargins(8, 5, 8, 5)
            cl.setSpacing(6)
            icon = QLabel()
            icon.setPixmap(get_sprite_pixmap(entry.sprite_id, 24))
            icon.setFixedSize(24, 24)
            text = QLabel(entry.label)
            text.setStyleSheet("font-size: 11px; font-weight: 600; color: #f1f5f9;")
            cl.addWidget(icon)
            cl.addWidget(text, 1)
            grid.addWidget(chip, i // cols, i % cols)
        return container

    def _get_active_bank(self) -> QuestionBank:
        for bank in self._banks:
            if bank.id == self._active_bank_id:
                return bank
        self._active_bank_id = self._banks[0].id
        return self._banks[0]

    def _get_current_question(self) -> Question | None:
        bank = self._get_active_bank()
        if 0 <= self._question_index < len(bank.questions):
            return bank.questions[self._question_index]
        return None

    def _build_quiz_state(self) -> GameState:
        bank = self._get_active_bank()
        current_q = (
            bank.questions[0] if bank.questions else None
        ) if self._phase in ("idle", "finished") else self._get_current_question()
        dwell_progress = (
            min(1.0, self._dwell_elapsed / self._quiz_settings.dwell_time_sec)
            if self._quiz_settings.dwell_time_sec > 0
            else 0.0
        )
        return GameState(
            phase=self._phase,
            bank_name=bank.name,
            question_index=self._question_index,
            total_questions=len(bank.questions),
            current_question=current_q,
            score=self._score,
            correct_count=self._correct_count,
            time_left_sec=max(0.0, self._time_left_sec),
            question_time_sec=self._quiz_settings.question_time_sec,
            active_zone=self._active_zone,
            dwell_progress=dwell_progress,
            feedback=self._feedback,
        )

    def _refresh_screens(self) -> None:
        screens = QGuiApplication.screens()
        prev_index = self._screen_combo.currentIndex()
        self._screen_combo.clear()
        for idx, scr in enumerate(screens):
            geo = scr.geometry()
            label = f"{idx + 1}: {scr.name()} ({geo.width()}×{geo.height()})"
            self._screen_combo.addItem(label, scr)
        if len(screens) > 1 and prev_index < 0:
            self._screen_combo.setCurrentIndex(1)
        elif 0 <= prev_index < len(screens):
            self._screen_combo.setCurrentIndex(prev_index)

    def _selected_screen(self) -> QScreen | None:
        data = self._screen_combo.currentData()
        if isinstance(data, QScreen):
            return data
        screens = QGuiApplication.screens()
        return screens[0] if screens else None

    def _on_projector_visibility(self, visible: bool) -> None:
        self._projector_open = visible
        self._proj_status.setText("Proyector conectado" if visible else "Proyector desconectado")
        self._proj_status.setProperty("role", "statusOnline" if visible else "statusOffline")
        self._btn_projector.setText("Cerrar proyector" if visible else "Abrir proyector")
        self._repolish(self._proj_status)

    def _repolish(self, widget: QWidget) -> None:
        style = widget.style()
        style.unpolish(widget)
        style.polish(widget)
        widget.update()

    def _toggle_projector(self) -> None:
        if self._projector_open:
            self._projector.close()
        else:
            screens = QGuiApplication.screens()
            use_fullscreen = len(screens) >= 2
            screen = self._selected_screen()
            self._projector.open_on_screen(screen, fullscreen=use_fullscreen)
            self._push_state()

    def _on_projector_start(self) -> None:
        if self._mode == "quiz":
            if self._phase in ("idle", "finished"):
                self._start_quiz()
        elif self._oaxaca.get_phase() in ("idle", "finished"):
            self._start_oaxaca()

    def _on_projector_space(self) -> None:
        if self._mode == "quiz":
            if self._phase in ("idle", "finished"):
                self._start_quiz()
            elif self._phase in ("playing", "paused"):
                self._toggle_pause_quiz()
        else:
            oax_phase = self._oaxaca.get_phase()
            if oax_phase in ("idle", "finished"):
                self._start_oaxaca()
            elif oax_phase in ("playing", "paused"):
                self._toggle_pause_oaxaca()

    def _on_projector_next(self) -> None:
        if self._mode == "quiz" and self._phase in ("playing", "paused", "feedback"):
            self._advance_question()

    def _on_projector_reset(self) -> None:
        if self._mode == "quiz":
            self._reset_quiz()
        else:
            self._reset_oaxaca()

    def _toggle_sound(self) -> None:
        self._quiz_settings.sound_enabled = not self._quiz_settings.sound_enabled
        self._sound.set_enabled(self._quiz_settings.sound_enabled)
        save_settings(self._quiz_settings, self._oaxaca_settings)
        self._render_sound_button()

    def _render_sound_button(self) -> None:
        self._btn_sound.setText("Sonido: ON" if self._quiz_settings.sound_enabled else "Sonido: OFF")

    def _switch_mode(self, mode: GameMode) -> None:
        if self._mode == mode:
            self._render_mode_layout()
            return
        if self._mode == "quiz" and self._phase == "playing":
            self._phase = "paused"
        if self._mode == "oaxaca" and self._oaxaca.get_phase() == "playing":
            self._oaxaca.pause()
        self._mode = mode
        self._active_zone = None
        self._dwell_elapsed = 0.0
        self._lost_zone_since = None
        self._last_tick_stage = -1
        self._render_all_ui()
        self._push_state()

    def _render_mode_layout(self) -> None:
        is_quiz = self._mode == "quiz"
        self._btn_mode_quiz.setChecked(is_quiz)
        self._btn_mode_oax.setChecked(not is_quiz)
        self._dock_stack.setCurrentIndex(0 if is_quiz else 1)
        self._stage_title.setText(
            "Vista de Cámara — Cuestionario" if is_quiz else "Vista de Cámara — Atrapa lo de Oaxaca"
        )

    def _render_camera_controls(self) -> None:
        self._model_chip.setText(self._model_status)
        self._btn_camera.setText("Desactivar cámara" if self._camera_active else "Activar cámara")
        self._btn_camera.setProperty("variant", "danger" if self._camera_active else "secondary")
        self._btn_mouse_sim.setText(f"Simulación con mouse: {'ON' if self._mouse_sim else 'OFF'}")
        self._btn_mouse_sim.setProperty("variant", "toggleActive" if self._mouse_sim else "secondary")
        self._repolish(self._btn_camera)
        self._repolish(self._btn_mouse_sim)

    def _render_bank_summary(self) -> None:
        bank = self._get_active_bank()
        count = len(bank.questions)
        word = "pregunta" if count == 1 else "preguntas"
        self._bank_name_lbl.setText(bank.name)
        self._bank_count_lbl.setText(f"{count} {word}")
        self._btn_manage_questions.setText(f"Gestionar preguntas ({count})")

    def _render_quiz_controls(self) -> None:
        has_q = len(self._get_active_bank().questions) > 0
        self._btn_start.setEnabled(has_q and self._phase not in ("playing", "feedback"))
        self._btn_pause.setEnabled(self._phase in ("playing", "paused"))
        self._btn_pause.setText("Reanudar" if self._phase == "paused" else "Pausar")
        self._btn_next.setEnabled(has_q and self._phase not in ("idle", "finished"))
        self._btn_reset.setEnabled(not (self._phase == "idle" and self._score == 0 and self._question_index == 0))
        labels = {
            "idle": "En espera",
            "playing": "En juego",
            "paused": "Pausado",
            "feedback": "Resultado",
            "finished": "Finalizado",
        }
        roles = {"playing": "chipEmerald", "paused": "chipAmber"}
        self._quiz_phase_chip.setText(labels[self._phase])
        self._quiz_phase_chip.setProperty("role", roles.get(self._phase, "chip"))
        self._repolish(self._quiz_phase_chip)

    def _render_oaxaca_controls(self) -> None:
        phase = self._oaxaca.get_phase()
        self._btn_oax_start.setEnabled(phase != "playing")
        self._btn_oax_pause.setEnabled(phase in ("playing", "paused"))
        self._btn_oax_pause.setText("Reanudar" if phase == "paused" else "Pausar")
        self._btn_oax_reset.setEnabled(phase != "idle")
        labels = {
            "idle": "En espera",
            "playing": "En juego",
            "paused": "Pausado",
            "finished": "Finalizado",
        }
        roles = {"playing": "chipEmerald", "paused": "chipAmber"}
        self._oax_phase_chip.setText(labels[phase])
        self._oax_phase_chip.setProperty("role", roles.get(phase, "chip"))
        self._repolish(self._oax_phase_chip)

    def _render_preview(self) -> None:
        count = len(self._last_hands) if self._camera_active else (1 if self._mouse_sim and self._mouse_pointer else 0)
        self._hands_chip.setText("1 mano" if count == 1 else f"{count} manos")

        if self._mode == "quiz":
            bank = self._get_active_bank()
            q = self._get_current_question()
            pct = (
                round(min(1.0, self._dwell_elapsed / self._quiz_settings.dwell_time_sec) * 100)
                if self._quiz_settings.dwell_time_sec > 0
                else 0
            )
            zone_lbl = LETTERS[self._active_zone] if self._active_zone is not None else "—"
            hand_lbl = (
                f"M{self._active_hand_slot + 1}"
                if self._active_hand_slot is not None
                else ("Mouse" if self._mouse_sim and self._mouse_pointer else "—")
            )
            idx_text = f"{min(self._question_index + 1, len(bank.questions))}/{len(bank.questions)}" if bank.questions else "0/0"
            self._preview_stats.setText(
                f"Pregunta: {idx_text}   |   Puntaje: {self._score}   |   "
                f"Tiempo: {math.ceil(max(0.0, self._time_left_sec))}s   |   Mano: {hand_lbl}   |   Zona: {zone_lbl} ({pct}%)"
            )
            self._preview_question.setText(q.text if q else 'Agrega preguntas en "Gestionar preguntas" para comenzar.')
        else:
            st = self._oaxaca.get_state()
            speed_map = {"slow": "Lento", "normal": "Normal", "fast": "Rápido"}
            self._preview_stats.setText(
                f"Tiempo: {math.ceil(st.time_left_sec)}s   |   Puntaje: {st.score}   |   "
                f"Combo: x{st.combo}   |   Aciertos: {st.hits}   |   Errores: {st.misses}   |   Velocidad: {speed_map[st.speed]}"
            )
            self._preview_question.setText(
                "Atrapa los alimentos tradicionales de Oaxaca con ambas manos y evita la comida chatarra."
            )

    def _render_all_ui(self) -> None:
        self._render_sound_button()
        self._render_mode_layout()
        self._render_camera_controls()
        self._render_bank_summary()
        self._render_quiz_controls()
        self._render_oaxaca_controls()
        self._render_preview()

    def _on_quiz_time_changed(self, val: int) -> None:
        self._quiz_settings.question_time_sec = val
        save_settings(self._quiz_settings, self._oaxaca_settings)
        if self._phase == "idle":
            self._time_left_sec = float(val)
        self._render_preview()
        self._push_state()

    def _on_dwell_changed(self, val: float) -> None:
        self._quiz_settings.dwell_time_sec = round(val, 1)
        save_settings(self._quiz_settings, self._oaxaca_settings)
        self._push_state()

    def _on_oax_dur_changed(self, val: int) -> None:
        self._oaxaca_settings.duration_sec = val
        save_settings(self._quiz_settings, self._oaxaca_settings)
        self._oaxaca.update_settings(self._oaxaca_settings)
        self._render_preview()
        self._push_state()

    def _on_oax_speed_changed(self, _idx: int) -> None:
        speed = self._combo_oax_speed.currentData()
        if speed in ("slow", "normal", "fast"):
            self._oaxaca_settings.speed = speed
            save_settings(self._quiz_settings, self._oaxaca_settings)
            self._oaxaca.update_settings(self._oaxaca_settings)
            self._render_preview()
            self._push_state()

    def _open_questions_dialog(self) -> None:
        curr_idx = self._question_index if self._phase in ("playing", "paused", "feedback") else -1
        dlg = QuestionsDialog(self._banks, self._active_bank_id, curr_idx, parent=self)

        def on_changed() -> None:
            self._active_bank_id = dlg.active_bank_id
            save_banks_state(self._banks, self._active_bank_id)
            bank = self._get_active_bank()
            if self._question_index >= len(bank.questions):
                self._question_index = max(0, len(bank.questions) - 1)
            self._render_bank_summary()
            self._render_quiz_controls()
            self._render_preview()
            self._push_state()

        dlg.banks_changed.connect(on_changed)
        dlg.exec()

    def _ensure_input_active(self) -> None:
        if not self._camera_active and not self._mouse_sim:
            self._auto_camera_fallback = True
            self._start_camera()

    def _start_quiz(self) -> None:
        if not self._get_active_bank().questions:
            return
        self._ensure_input_active()
        self._feedback_timer.stop()
        self._question_index = 0
        self._score = 0
        self._correct_count = 0
        self._time_left_sec = float(self._quiz_settings.question_time_sec)
        self._active_zone = None
        self._dwell_elapsed = 0.0
        self._start_dwell_elapsed = 0.0
        self._lost_zone_since = None
        self._last_tick_stage = -1
        self._feedback = None
        self._phase = "playing"
        self._render_quiz_controls()
        self._render_preview()
        self._push_state()

    def _toggle_pause_quiz(self) -> None:
        if self._phase == "playing":
            self._phase = "paused"
        elif self._phase == "paused":
            self._phase = "playing"
        self._render_quiz_controls()
        self._render_preview()
        self._push_state()

    def _advance_question(self) -> None:
        self._feedback_timer.stop()
        bank = self._get_active_bank()
        if self._question_index + 1 >= len(bank.questions):
            self._phase = "finished"
            self._active_zone = None
            self._dwell_elapsed = 0.0
            self._lost_zone_since = None
            self._last_tick_stage = -1
            self._feedback = None
            self._sound.play_finish()
        else:
            self._question_index += 1
            self._time_left_sec = float(self._quiz_settings.question_time_sec)
            self._active_zone = None
            self._dwell_elapsed = 0.0
            self._lost_zone_since = None
            self._last_tick_stage = -1
            self._feedback = None
            self._phase = "playing"
        self._render_quiz_controls()
        self._render_preview()
        self._push_state()

    def _resolve_answer(self, selected_index: int | None, is_timeout: bool) -> None:
        if self._phase != "playing":
            return
        q = self._get_current_question()
        if q is None:
            return
        is_correct = (not is_timeout) and selected_index == q.correct_index
        if is_correct:
            self._score += 100
            self._correct_count += 1
            self._sound.play_correct()
        elif is_timeout:
            self._sound.play_timeout()
        else:
            self._sound.play_incorrect()

        self._feedback = FeedbackResult(
            selected_index=selected_index,
            correct_index=q.correct_index,
            is_correct=is_correct,
            is_timeout=is_timeout,
        )
        self._phase = "feedback"
        self._dwell_elapsed = 0.0
        self._lost_zone_since = None
        self._last_tick_stage = -1
        self._render_quiz_controls()
        self._render_preview()
        self._push_state()
        self._feedback_timer.start(2500)

    def _reset_quiz(self) -> None:
        self._feedback_timer.stop()
        self._phase = "idle"
        self._question_index = 0
        self._score = 0
        self._correct_count = 0
        self._time_left_sec = float(self._quiz_settings.question_time_sec)
        self._active_zone = None
        self._dwell_elapsed = 0.0
        self._lost_zone_since = None
        self._last_tick_stage = -1
        self._feedback = None
        self._render_quiz_controls()
        self._render_preview()
        self._push_state()

    def _start_oaxaca(self) -> None:
        self._ensure_input_active()
        self._start_dwell_elapsed = 0.0
        self._oaxaca.start()
        self._render_oaxaca_controls()
        self._render_preview()
        self._push_state()

    def _toggle_pause_oaxaca(self) -> None:
        self._oaxaca.toggle_pause()
        self._render_oaxaca_controls()
        self._render_preview()
        self._push_state()

    def _reset_oaxaca(self) -> None:
        self._oaxaca.reset()
        self._render_oaxaca_controls()
        self._render_preview()
        self._push_state()

    def _selected_camera(self) -> CameraDevice | None:
        data = self._camera_combo.currentData()
        if isinstance(data, CameraDevice):
            return data
        return None

    def _update_realsense_controls(self) -> None:
        dev = self._selected_camera()
        is_rs = dev is not None and dev.backend == "realsense"
        self._realsense_bar.setVisible(is_rs)

    def _refresh_cameras(self) -> None:
        prev = self._selected_camera()
        prev_key = (prev.backend, prev.device_id) if prev is not None else None
        devices = list_cameras()
        self._camera_combo.blockSignals(True)
        self._camera_combo.clear()
        restore_idx = 0
        if not devices:
            self._camera_combo.addItem("Sin cámaras detectadas", None)
        else:
            for idx, dev in enumerate(devices):
                self._camera_combo.addItem(dev.label, dev)
                if prev_key is not None and (dev.backend, dev.device_id) == prev_key:
                    restore_idx = idx
            self._camera_combo.setCurrentIndex(restore_idx)
        self._camera_combo.blockSignals(False)
        self._update_realsense_controls()

    def _on_camera_selection_changed(self, _index: int) -> None:
        self._update_realsense_controls()
        if self._camera_active and self._selected_camera() is not None:
            self._stop_vision()
            self._start_camera()

    def _on_depth_filter_changed(self) -> None:
        if self._vision is not None:
            self._vision.set_depth_filter(
                self._chk_depth_filter.isChecked(),
                self._spin_max_depth.value(),
            )

    def _stop_vision(self) -> None:
        if self._vision is not None:
            self._vision.stop()
            self._vision = None
        self._camera_active = False
        self._last_hands = []
        self._active_hand_slot = None
        self._stage.set_frame(None)

    def _start_camera(self) -> None:
        device = self._selected_camera()
        if device is None:
            self._refresh_cameras()
            device = self._selected_camera()
        if device is None:
            fallback = self._auto_camera_fallback
            self._auto_camera_fallback = False
            self._camera_active = False
            if fallback:
                self._mouse_sim = True
                self._model_status = "Sin webcam detectada — Simulación con mouse activa"
            else:
                self._model_status = "No se detectaron cámaras disponibles"
            self._render_camera_controls()
            self._render_preview()
            return
        self._mouse_sim = False
        self._mouse_pointer = None
        self._camera_active = True
        self._model_status = "Cargando modelo MediaPipe local..."
        self._vision = VisionWorker(
            device=device,
            depth_filter_enabled=self._chk_depth_filter.isChecked(),
            max_depth_meters=self._spin_max_depth.value(),
            parent=self,
        )
        self._vision.hands_ready.connect(self._on_vision_hands)
        self._vision.preview_ready.connect(self._on_vision_preview)
        self._vision.status_changed.connect(self._on_vision_status)
        self._vision.error_occurred.connect(self._on_vision_error)
        self._vision.start()
        self._render_camera_controls()

    def _toggle_camera(self) -> None:
        if self._camera_active:
            self._auto_camera_fallback = False
            self._stop_vision()
            self._model_status = "Cámara desactivada"
            self._render_camera_controls()
            self._render_preview()
            return
        self._auto_camera_fallback = False
        self._start_camera()

    def _toggle_mouse_sim(self) -> None:
        self._mouse_sim = not self._mouse_sim
        if self._mouse_sim and self._camera_active:
            self._auto_camera_fallback = False
            self._stop_vision()
            self._model_status = "Cámara desactivada (modo mouse activo)"
        if not self._mouse_sim:
            self._mouse_pointer = None
        self._render_camera_controls()
        self._render_preview()

    def _on_vision_hands(self, hands: list[TrackedHand]) -> None:
        if not self._camera_active:
            return
        self._last_hands = hands

    def _on_vision_preview(self, image: QImage) -> None:
        worker = self._vision
        if self._camera_active:
            self._stage.set_frame(image)
        if worker is not None:
            worker.ack_preview()

    def _on_vision_status(self, message: str) -> None:
        if "activa" in message:
            self._auto_camera_fallback = False
        self._model_status = message
        self._model_chip.setText(message)

    def _on_vision_error(self, message: str) -> None:
        fallback = self._auto_camera_fallback
        self._auto_camera_fallback = False
        self._stop_vision()
        if fallback:
            self._mouse_sim = True
            self._model_status = "Sin webcam detectada — Simulación con mouse activa"
        else:
            self._model_status = f"Error: {message}"
        self._render_camera_controls()
        self._render_preview()

    def _on_mouse_moved(self, point: NormalizedPoint) -> None:
        if self._mouse_sim and not self._camera_active:
            self._mouse_pointer = point

    def _on_mouse_left(self) -> None:
        self._mouse_pointer = None

    def _select_highest_hand(self, hands: list[TrackedHand]) -> TrackedHand | None:
        if not hands:
            return None
        return min(hands, key=lambda h: h.pointer.y)

    def _simulation_tick(self) -> None:
        now = time.monotonic()
        dt = min(0.15, max(0.0, now - self._last_tick_mono))
        self._last_tick_mono = now
        now_ms = now * 1000.0

        bank = self._get_active_bank()
        current_q = self._get_current_question() or (bank.questions[0] if bank.questions else None)
        option_count: OptionCount = current_q.option_count if current_q else 3
        option_labels = list(current_q.options) if current_q else ["Opción A", "Opción B", "Opción C"]

        if self._mode == "quiz":
            highest = self._select_highest_hand(self._last_hands) if self._camera_active else None
            self._active_hand_slot = highest.slot if highest else None
            active_ptr = (
                highest.pointer
                if self._camera_active and highest is not None
                else (self._mouse_pointer if (not self._camera_active and self._mouse_sim) else None)
            )
            detected_zone = (
                min(option_count - 1, max(0, int(active_ptr.x * option_count)))
                if active_ptr is not None
                else None
            )

            if self._phase == "playing":
                self._time_left_sec -= dt
                if self._time_left_sec <= 0.0:
                    self._time_left_sec = 0.0
                    self._resolve_answer(None, True)
                else:
                    if detected_zone is None:
                        if self._active_zone is not None:
                            if self._lost_zone_since is None:
                                self._lost_zone_since = now_ms
                            elif now_ms - self._lost_zone_since >= DWELL_GRACE_MS:
                                self._active_zone = None
                                self._dwell_elapsed = 0.0
                                self._last_tick_stage = -1
                                self._lost_zone_since = None
                    else:
                        self._lost_zone_since = None
                        if detected_zone != self._active_zone:
                            self._active_zone = detected_zone
                            self._dwell_elapsed = 0.0
                            self._last_tick_stage = 0
                            self._sound.play_tick(0)
                        else:
                            self._dwell_elapsed += dt
                            prog = (
                                self._dwell_elapsed / self._quiz_settings.dwell_time_sec
                                if self._quiz_settings.dwell_time_sec > 0
                                else 1.0
                            )
                            if prog >= 0.66 and self._last_tick_stage < 2:
                                self._sound.play_tick(2)
                                self._last_tick_stage = 2
                            elif prog >= 0.33 and self._last_tick_stage < 1:
                                self._sound.play_tick(1)
                                self._last_tick_stage = 1
                            if self._dwell_elapsed >= self._quiz_settings.dwell_time_sec:
                                self._resolve_answer(self._active_zone, False)
            else:
                self._active_zone = detected_zone
                self._dwell_elapsed = 0.0
                self._lost_zone_since = None
        else:
            self._active_hand_slot = None
            self._active_zone = None
            self._dwell_elapsed = 0.0
            self._lost_zone_since = None
            if self._camera_active:
                pointers = [OaxacaPointer(slot=h.slot, x=h.pointer.x, y=h.pointer.y) for h in self._last_hands]
            elif self._mouse_sim and self._mouse_pointer is not None:
                pointers = [OaxacaPointer(slot=0, x=self._mouse_pointer.x, y=self._mouse_pointer.y)]
            else:
                pointers = []
            if self._oaxaca.step(dt, pointers):
                self._render_oaxaca_controls()

        if self._projector_open:
            is_idle = (self._mode == "quiz" and self._phase == "idle") or (
                self._mode == "oaxaca" and self._oaxaca.get_phase() == "idle"
            )
            if is_idle:
                candidate_points: list[NormalizedPoint] = []
                if self._camera_active and self._last_hands:
                    candidate_points = [h.pointer for h in self._last_hands]
                elif not self._camera_active and self._mouse_sim and self._mouse_pointer is not None:
                    candidate_points = [self._mouse_pointer]
                on_start = any(
                    self._projector.is_point_on_start_button(self._mode, pt) for pt in candidate_points
                )
                if on_start:
                    self._start_dwell_elapsed += dt
                    if self._start_dwell_elapsed >= START_DWELL_SEC:
                        self._start_dwell_elapsed = 0.0
                        self._on_projector_start()
                else:
                    self._start_dwell_elapsed = 0.0
            else:
                self._start_dwell_elapsed = 0.0
        else:
            self._start_dwell_elapsed = 0.0

        oax_state = self._oaxaca.get_state()
        dwell_progress = (
            min(1.0, self._dwell_elapsed / self._quiz_settings.dwell_time_sec)
            if self._mode == "quiz" and self._phase == "playing" and self._quiz_settings.dwell_time_sec > 0
            else 0.0
        )
        self._stage.update_overlay(
            mode=self._mode,
            has_camera=self._camera_active,
            mouse_sim=self._mouse_sim,
            option_count=option_count,
            option_labels=option_labels,
            active_zone=self._active_zone,
            dwell_progress=dwell_progress,
            hands=self._last_hands if self._camera_active else [],
            active_hand_slot=self._active_hand_slot,
            mouse_pointer=self._mouse_pointer,
            oaxaca_state=oax_state,
        )
        self._render_preview()
        self._push_state(oax_state)

    def _push_state(self, oax_state: OaxacaState | None = None) -> None:
        if not self._projector_open:
            return
        start_progress = min(1.0, self._start_dwell_elapsed / START_DWELL_SEC) if START_DWELL_SEC > 0 else 0.0
        self._projector.update_state(
            self._mode,
            self._build_quiz_state(),
            oax_state if oax_state is not None else self._oaxaca.get_state(),
            self._last_hands if self._camera_active else [],
            self._active_hand_slot if self._camera_active else None,
            self._mouse_pointer if (not self._camera_active and self._mouse_sim) else None,
            start_progress,
        )

    def closeEvent(self, event) -> None:
        self._tick_timer.stop()
        self._feedback_timer.stop()
        self._stop_vision()
        self._projector.close()
        self._sound.cleanup()
        super().closeEvent(event)
