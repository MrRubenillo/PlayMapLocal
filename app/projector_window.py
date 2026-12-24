import math

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetricsF,
    QKeySequence,
    QLinearGradient,
    QPainter,
    QPen,
    QRadialGradient,
    QScreen,
    QShortcut,
)
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from app.models import LETTERS, GameState, NormalizedPoint, OaxacaState, TrackedHand
from app.oaxaca_engine import paint_oaxaca_scene

SPEED_LABELS = {
    "slow": "Lento",
    "normal": "Normal",
    "fast": "Rápido",
}

ZONE_COLORS = (
    ("#38bdf8", QColor(56, 189, 248, 22), QColor(56, 189, 248, 55), QColor(56, 189, 248, 70)),
    ("#f5b82e", QColor(245, 184, 46, 22), QColor(245, 184, 46, 55), QColor(245, 184, 46, 70)),
    ("#34d399", QColor(52, 211, 153, 22), QColor(52, 211, 153, 55), QColor(52, 211, 153, 70)),
)

HAND_COLORS = ("#f5b82e", "#38bdf8")


def _draw_start_button(
    painter: QPainter,
    rect: QRectF,
    label: str,
    scale: float,
    hovered: bool,
    dwell_progress: float,
) -> None:
    radius = rect.height() / 2.0
    clamped = max(0.0, min(1.0, dwell_progress))

    painter.save()
    if hovered or clamped > 0.0:
        glow = QColor(245, 184, 46, 72)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(glow)
        painter.drawRoundedRect(rect.adjusted(-6.0, -6.0, 6.0, 6.0), radius + 6.0, radius + 6.0)

    painter.setBrush(QColor("#f8c652") if hovered else QColor("#f5b82e"))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawRoundedRect(rect, radius, radius)

    if clamped > 0.0:
        painter.save()
        painter.setClipRect(rect)
        fill_w = rect.width() * clamped
        painter.setBrush(QColor(16, 185, 129, 155))
        painter.drawRoundedRect(QRectF(rect.x(), rect.y(), fill_w, rect.height()), radius, radius)
        painter.restore()

        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor("#34d399"), 3.2))
        painter.drawRoundedRect(rect.adjusted(-2.0, -2.0, 2.0, 2.0), radius + 2.0, radius + 2.0)

    font = QFont()
    font.setPixelSize(int(17 * scale))
    font.setWeight(QFont.Weight.ExtraBold)
    painter.setFont(font)
    painter.setPen(QColor("#0d1424"))
    painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, label)
    painter.restore()


def _draw_projector_pointer(
    painter: QPainter,
    rect: QRectF,
    pointer: NormalizedPoint,
    color_hex: str,
    dwell_progress: float,
    is_primary: bool,
    label: str | None,
) -> None:
    px = rect.x() + pointer.x * rect.width()
    py = rect.y() + pointer.y * rect.height()
    unit = min(rect.width() / (16.0 / 9.0), rect.height())
    radius = max(20.0, unit * (0.036 if is_primary else 0.025))
    color = QColor(color_hex)

    painter.save()
    if not is_primary:
        painter.setOpacity(0.55)

    halo = QColor(color)
    halo.setAlpha(68 if is_primary else 42)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(halo)
    painter.drawEllipse(QPointF(px, py), radius * 1.28, radius * 1.28)

    painter.setBrush(QColor(13, 20, 36, 125 if is_primary else 85))
    painter.setPen(QPen(QColor(241, 245, 249, 165) if is_primary else color, 2.6 if is_primary else 2.0))
    painter.drawEllipse(QPointF(px, py), radius, radius)

    if is_primary and dwell_progress > 0.0:
        arc_rect = QRectF(px - radius, py - radius, radius * 2.0, radius * 2.0)
        painter.setPen(QPen(color, 5.0))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawArc(arc_rect, 90 * 16, -int(round(360 * 16 * min(1.0, dwell_progress))))

    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(color)
    dot_r = max(5.0, radius * 0.28)
    painter.drawEllipse(QPointF(px, py), dot_r, dot_r)

    if label:
        font = QFont()
        font.setPixelSize(max(11, int(round(radius * 0.44))))
        font.setWeight(QFont.Weight.Bold)
        painter.setFont(font)
        painter.setPen(QColor("#f1f5f9"))
        painter.drawText(
            QRectF(px - 34.0, max(rect.y() + 6.0, py - radius - 24.0), 68.0, 20.0),
            Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignBottom,
            label,
        )
    painter.restore()


class QuizProjectorCanvas(QWidget):
    start_requested = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setMouseTracking(True)
        self._state: GameState | None = None
        self._hands: list[TrackedHand] = []
        self._active_hand_slot: int | None = None
        self._mouse_pointer: NormalizedPoint | None = None
        self._start_dwell_progress = 0.0
        self._start_btn_rect = QRectF()
        self._btn_hovered = False

    def set_state(
        self,
        state: GameState,
        hands: list[TrackedHand],
        active_hand_slot: int | None,
        mouse_pointer: NormalizedPoint | None,
        start_dwell_progress: float,
    ) -> None:
        self._state = state
        self._hands = hands
        self._active_hand_slot = active_hand_slot
        self._mouse_pointer = mouse_pointer
        self._start_dwell_progress = start_dwell_progress
        self.update()

    def is_point_on_start_button(self, point: NormalizedPoint) -> bool:
        if self._state is None or self._state.phase != "idle" or self._start_btn_rect.isEmpty():
            return False
        px = point.x * self.width()
        py = point.y * self.height()
        return self._start_btn_rect.adjusted(-12.0, -12.0, 12.0, 12.0).contains(QPointF(px, py))

    def mouseMoveEvent(self, event) -> None:
        if self._state is not None and self._state.phase == "idle" and not self._start_btn_rect.isEmpty():
            hovered = self._start_btn_rect.contains(event.position())
            if hovered != self._btn_hovered:
                self._btn_hovered = hovered
                self.setCursor(Qt.CursorShape.PointingHandCursor if hovered else Qt.CursorShape.ArrowCursor)
                self.update()
        elif self._btn_hovered:
            self._btn_hovered = False
            self.setCursor(Qt.CursorShape.ArrowCursor)
            self.update()

    def mousePressEvent(self, event) -> None:
        if (
            event.button() == Qt.MouseButton.LeftButton
            and self._state is not None
            and self._state.phase == "idle"
            and self._start_btn_rect.contains(event.position())
        ):
            self.start_requested.emit()
            return
        super().mousePressEvent(event)

    def _draw_backdrop(self, painter: QPainter, rect: QRectF) -> None:
        grad = QLinearGradient(0.0, 0.0, 0.0, rect.height())
        grad.setColorAt(0.0, QColor("#0a101d"))
        grad.setColorAt(1.0, QColor("#0d1424"))
        painter.fillRect(rect, grad)

        glow = QRadialGradient(rect.width() * 0.5, rect.height() * 0.15, rect.width() * 0.55)
        glow.setColorAt(0.0, QColor(245, 184, 46, 20))
        glow.setColorAt(1.0, QColor(245, 184, 46, 0))
        painter.fillRect(rect, glow)

    def _draw_centered_card(
        self,
        painter: QPainter,
        rect: QRectF,
        badge: str,
        title: str,
        subtitle: str,
        footer: str,
        stats: list[tuple[str, str]] | None = None,
    ) -> None:
        w, h = rect.width(), rect.height()
        scale = max(0.65, min(1.3, min(w / 1280.0, h / 720.0)))
        card_w = min(w * 0.8, 860.0)
        pad_x = 48.0 * scale
        pad_y = 36.0 * scale
        inner_w = max(200.0, card_w - pad_x * 2.0)

        badge_font = QFont()
        badge_font.setPixelSize(int(14 * scale))
        badge_font.setWeight(QFont.Weight.ExtraBold)
        badge_h = 36.0 * scale

        title_font = QFont()
        title_font.setPixelSize(int((54 if stats else 44) * scale))
        title_font.setWeight(QFont.Weight.ExtraBold)
        title_fm = QFontMetricsF(title_font)
        title_bounds = title_fm.boundingRect(QRectF(0.0, 0.0, inner_w, h * 0.4), Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, title)
        title_h = max(56.0 * scale, title_bounds.height() + 12.0 * scale)

        stats_h = 96.0 * scale if stats else 0.0

        sub_font = QFont()
        sub_font.setPixelSize(int(20 * scale))
        sub_font.setWeight(QFont.Weight.Medium)
        sub_fm = QFontMetricsF(sub_font)
        sub_bounds = sub_fm.boundingRect(QRectF(0.0, 0.0, inner_w, h * 0.25), Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, subtitle)
        sub_h = max(34.0 * scale, sub_bounds.height() + 8.0 * scale)

        btn_h = 50.0 * scale if footer else 0.0
        gap_sm = 20.0 * scale
        gap_md = 28.0 * scale

        content_h = badge_h + gap_md + title_h + gap_sm + sub_h
        if stats:
            content_h += gap_sm + stats_h
        if footer:
            content_h += gap_md + btn_h

        card_h = max(min(h * 0.68, 460.0), content_h + pad_y * 2.0)
        card_h = min(card_h, h * 0.88)
        card_rect = QRectF((w - card_w) / 2.0, (h - card_h) / 2.0, card_w, card_h)

        painter.setBrush(QColor("#141d31"))
        painter.setPen(QPen(QColor(255, 255, 255, 24), 1.5))
        painter.drawRoundedRect(card_rect, 24.0, 24.0)

        cur_y = card_rect.y() + max(pad_y, (card_h - content_h) / 2.0)

        painter.setFont(badge_font)
        bw = min(inner_w, max(220.0 * scale, painter.fontMetrics().horizontalAdvance(badge) + 42.0))
        badge_rect = QRectF(card_rect.center().x() - bw / 2.0, cur_y, bw, badge_h)
        painter.setBrush(QColor(245, 184, 46, 32))
        painter.setPen(QPen(QColor(245, 184, 46, 140), 1.4))
        painter.drawRoundedRect(badge_rect, badge_h / 2.0, badge_h / 2.0)
        painter.setPen(QColor("#f5b82e"))
        painter.drawText(badge_rect, Qt.AlignmentFlag.AlignCenter, badge)
        cur_y = badge_rect.bottom() + gap_md

        painter.setFont(title_font)
        painter.setPen(QColor("#f1f5f9"))
        title_rect = QRectF(card_rect.x() + pad_x, cur_y, inner_w, title_h)
        painter.drawText(title_rect, Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, title)
        cur_y = title_rect.bottom() + gap_sm

        if stats:
            gap = 20.0 * scale
            sw = (inner_w - 40.0 * scale - gap * (len(stats) - 1)) / len(stats)
            sx = card_rect.x() + pad_x + 20.0 * scale
            for val, lbl in stats:
                sr = QRectF(sx, cur_y, sw, stats_h)
                painter.setBrush(QColor("#0d1424"))
                painter.setPen(QPen(QColor(255, 255, 255, 22), 1.2))
                painter.drawRoundedRect(sr, 16.0, 16.0)
                vf = QFont()
                vf.setPixelSize(int(30 * scale))
                vf.setWeight(QFont.Weight.ExtraBold)
                painter.setFont(vf)
                painter.setPen(QColor("#f5b82e"))
                painter.drawText(QRectF(sr.x(), sr.y() + 14.0 * scale, sr.width(), 42.0 * scale), Qt.AlignmentFlag.AlignCenter, val)
                lf = QFont()
                lf.setPixelSize(int(14 * scale))
                lf.setWeight(QFont.Weight.DemiBold)
                painter.setFont(lf)
                painter.setPen(QColor("#94a3b8"))
                painter.drawText(QRectF(sr.x(), sr.y() + 56.0 * scale, sr.width(), 28.0 * scale), Qt.AlignmentFlag.AlignCenter, lbl)
                sx += sw + gap
            cur_y += stats_h + gap_sm

        painter.setFont(sub_font)
        painter.setPen(QColor("#94a3b8"))
        sub_rect = QRectF(card_rect.x() + pad_x, cur_y, inner_w, sub_h)
        painter.drawText(sub_rect, Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, subtitle)
        cur_y = sub_rect.bottom() + gap_md

        if footer:
            fw = min(inner_w, 290.0 * scale)
            fr = QRectF(card_rect.center().x() - fw / 2.0, cur_y, fw, btn_h)
            self._start_btn_rect = fr
            _draw_start_button(painter, fr, footer, scale, self._btn_hovered, self._start_dwell_progress)
        else:
            self._start_btn_rect = QRectF()

    def _draw_live_pointers(self, painter: QPainter, rect: QRectF, dwell: float, active_zone: int | None) -> None:
        if self._hands:
            for hand in self._hands:
                is_primary = hand.slot == self._active_hand_slot or len(self._hands) == 1
                if is_primary and active_zone is not None and 0 <= active_zone < len(ZONE_COLORS):
                    color_hex = ZONE_COLORS[active_zone][0]
                else:
                    color_hex = HAND_COLORS[hand.slot % len(HAND_COLORS)]
                _draw_projector_pointer(
                    painter,
                    rect,
                    hand.pointer,
                    color_hex,
                    dwell if is_primary else 0.0,
                    is_primary,
                    f"M{hand.slot + 1} ★" if is_primary else f"M{hand.slot + 1}",
                )
        elif self._mouse_pointer is not None:
            color_hex = (
                ZONE_COLORS[active_zone][0]
                if active_zone is not None and 0 <= active_zone < len(ZONE_COLORS)
                else "#f5b82e"
            )
            _draw_projector_pointer(painter, rect, self._mouse_pointer, color_hex, dwell, True, None)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect())
        self._draw_backdrop(painter, rect)

        state = self._state
        if state is None:
            self._start_btn_rect = QRectF()
            self._draw_centered_card(
                painter,
                rect,
                "PLAYMAP LOCAL",
                "Esperando conexión",
                "Inicia el juego desde la ventana de Control.",
                "",
            )
            painter.end()
            return

        if state.phase == "idle":
            count_word = "pregunta lista" if state.total_questions == 1 else "preguntas listas"
            self._draw_centered_card(
                painter,
                rect,
                "CUESTIONARIO INTERACTIVO",
                state.bank_name,
                f"{state.total_questions} {count_word}  •  {state.question_time_sec}s por pregunta",
                "Listo para comenzar",
            )
            self._draw_live_pointers(painter, rect, self._start_dwell_progress, None)
            painter.end()
            return

        self._start_btn_rect = QRectF()

        if state.phase == "finished":
            accuracy = round((state.correct_count / state.total_questions) * 100) if state.total_questions > 0 else 0
            self._draw_centered_card(
                painter,
                rect,
                "¡CUESTIONARIO COMPLETADO!",
                f"{state.score} pts",
                state.bank_name,
                "",
                stats=[
                    (f"{state.correct_count} / {state.total_questions}", "Aciertos"),
                    (f"{accuracy}%", "Precisión"),
                ],
            )
            painter.end()
            return

        q = state.current_question
        if q is None:
            painter.end()
            return

        w, h = rect.width(), rect.height()
        scale = max(0.65, min(1.4, min(w / 1280.0, h / 720.0)))
        pad_x = max(28.0, w * 0.04)
        top_y = max(24.0, h * 0.04)
        hud_h = 62.0 * scale

        hud_font = QFont()
        hud_font.setPixelSize(int(18 * scale))
        hud_font.setWeight(QFont.Weight.Bold)
        painter.setFont(hud_font)

        prog_rect = QRectF(pad_x, top_y, 240.0 * scale, hud_h)
        painter.setBrush(QColor("#141d31"))
        painter.setPen(QPen(QColor(255, 255, 255, 26), 1.4))
        painter.drawRoundedRect(prog_rect, 14.0, 14.0)
        painter.setPen(QColor("#f1f5f9"))
        painter.drawText(prog_rect, Qt.AlignmentFlag.AlignCenter, f"Pregunta {state.question_index + 1} / {state.total_questions}")

        score_rect = QRectF(w - pad_x - 240.0 * scale, top_y, 240.0 * scale, hud_h)
        painter.setBrush(QColor("#141d31"))
        painter.setPen(QPen(QColor(255, 255, 255, 26), 1.4))
        painter.drawRoundedRect(score_rect, 14.0, 14.0)
        painter.setPen(QColor("#f5b82e"))
        painter.drawText(score_rect, Qt.AlignmentFlag.AlignCenter, f"Puntaje: {state.score}")

        timer_w = min(440.0 * scale, max(200.0, score_rect.left() - prog_rect.right() - 40.0))
        timer_rect = QRectF((w - timer_w) / 2.0, top_y, timer_w, hud_h)
        is_urgent = state.time_left_sec <= 5.0 and state.phase == "playing"
        timer_border = QColor("#f43f5e") if is_urgent else QColor(255, 255, 255, 26)
        painter.setBrush(QColor(244, 63, 94, 30) if is_urgent else QColor("#141d31"))
        painter.setPen(QPen(timer_border, 1.8 if is_urgent else 1.4))
        painter.drawRoundedRect(timer_rect, 14.0, 14.0)

        ratio = max(0.0, min(1.0, state.time_left_sec / state.question_time_sec)) if state.question_time_sec > 0 else 0.0
        track_rect = QRectF(timer_rect.x() + 18.0, timer_rect.bottom() - 16.0, timer_rect.width() - 36.0, 8.0)
        painter.setBrush(QColor(255, 255, 255, 24))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(track_rect, 4.0, 4.0)
        if ratio > 0.0:
            fill_rect = QRectF(track_rect.x(), track_rect.y(), track_rect.width() * ratio, track_rect.height())
            painter.setBrush(QColor("#f43f5e") if is_urgent else QColor("#f5b82e"))
            painter.drawRoundedRect(fill_rect, 4.0, 4.0)

        time_font = QFont()
        time_font.setPixelSize(int(24 * scale))
        time_font.setWeight(QFont.Weight.ExtraBold)
        painter.setFont(time_font)
        painter.setPen(QColor("#fda4af") if is_urgent else QColor("#f1f5f9"))
        painter.drawText(
            QRectF(timer_rect.x(), timer_rect.y() + 4.0, timer_rect.width(), timer_rect.height() - 22.0),
            Qt.AlignmentFlag.AlignCenter,
            f"{math.ceil(max(0.0, state.time_left_sec))}s",
        )

        q_top = top_y + hud_h + 26.0 * scale
        q_h = max(130.0 * scale, h * 0.25)
        q_rect = QRectF(pad_x, q_top, w - pad_x * 2.0, q_h)
        painter.setBrush(QColor("#141d31"))
        painter.setPen(QPen(QColor(255, 255, 255, 24), 1.4))
        painter.drawRoundedRect(q_rect, 22.0, 22.0)

        q_font = QFont()
        q_font.setPixelSize(int(36 * scale))
        q_font.setWeight(QFont.Weight.ExtraBold)
        painter.setFont(q_font)
        painter.setPen(QColor("#f1f5f9"))
        painter.drawText(
            q_rect.adjusted(36.0, 18.0, -36.0, -18.0),
            Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
            q.text,
        )

        grid_top = q_rect.bottom() + 28.0 * scale
        grid_h = max(180.0, h - grid_top - max(32.0, h * 0.06))
        count = len(q.options)
        gap = 24.0 * scale
        card_w = (w - pad_x * 2.0 - gap * (count - 1)) / count

        for idx, opt_text in enumerate(q.options):
            accent_hex, fill_idle, fill_active, bar_fill = ZONE_COLORS[idx % len(ZONE_COLORS)]
            accent = QColor(accent_hex)
            cr = QRectF(pad_x + idx * (card_w + gap), grid_top, card_w, grid_h)
            is_hovered = state.phase == "playing" and state.active_zone == idx
            dwell = max(0.0, min(1.0, state.dwell_progress)) if is_hovered else 0.0

            bg = QColor("#141d31")
            border = QColor(255, 255, 255, 24)
            border_w = 1.6
            dimmed = False

            if state.phase == "feedback" and state.feedback is not None:
                if idx == state.feedback.correct_index:
                    bg = QColor(16, 185, 129, 46)
                    border = QColor("#10b981")
                    border_w = 4.0
                elif state.feedback.selected_index == idx and not state.feedback.is_correct:
                    bg = QColor(244, 63, 94, 42)
                    border = QColor("#f43f5e")
                    border_w = 4.0
                else:
                    dimmed = True
            elif is_hovered:
                border = accent
                border_w = 4.0

            painter.save()
            if dimmed:
                painter.setOpacity(0.42)

            painter.setBrush(bg)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRoundedRect(cr, 22.0, 22.0)

            painter.setClipRect(cr)
            painter.fillRect(cr, fill_active if is_hovered else fill_idle)
            if dwell > 0.0:
                dh = cr.height() * dwell
                painter.fillRect(QRectF(cr.x(), cr.bottom() - dh, cr.width(), dh), bar_fill)
            painter.setClipping(False)

            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(border, border_w))
            painter.drawRoundedRect(cr, 22.0, 22.0)

            badge_s = 68.0 * scale
            badge_r = QRectF(cr.center().x() - badge_s / 2.0, cr.y() + 28.0 * scale, badge_s, badge_s)
            painter.setBrush(accent if is_hovered else QColor("#0d1424"))
            painter.setPen(QPen(accent, 2.2))
            painter.drawRoundedRect(badge_r, 18.0, 18.0)

            lf = QFont()
            lf.setPixelSize(int(34 * scale))
            lf.setWeight(QFont.Weight.ExtraBold)
            painter.setFont(lf)
            painter.setPen(QColor("#0d1424") if is_hovered else QColor("#f1f5f9"))
            painter.drawText(badge_r, Qt.AlignmentFlag.AlignCenter, LETTERS[idx])

            of = QFont()
            of.setPixelSize(int((32 if count == 2 else 26) * scale))
            of.setWeight(QFont.Weight.Bold)
            painter.setFont(of)
            painter.setPen(QColor("#f1f5f9"))
            opt_rect = QRectF(cr.x() + 24.0, badge_r.bottom() + 18.0 * scale, cr.width() - 48.0, cr.bottom() - badge_r.bottom() - 56.0 * scale)
            painter.drawText(opt_rect, Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, opt_text)

            bar_track = QRectF(cr.x() + 24.0, cr.bottom() - 22.0, cr.width() - 48.0, 8.0)
            painter.setBrush(QColor(255, 255, 255, 22))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRoundedRect(bar_track, 4.0, 4.0)
            if dwell > 0.0:
                painter.setBrush(accent)
                painter.drawRoundedRect(QRectF(bar_track.x(), bar_track.y(), bar_track.width() * dwell, bar_track.height()), 4.0, 4.0)

            painter.restore()

        if state.phase == "playing":
            self._draw_live_pointers(painter, rect, state.dwell_progress, state.active_zone)

        if state.phase == "feedback" and state.feedback is not None:
            if state.feedback.is_timeout:
                msg, bg_c, fg_c = "¡Tiempo agotado!", QColor("#f5b82e"), QColor("#0d1424")
            elif state.feedback.is_correct:
                msg, bg_c, fg_c = "¡Correcto! +100 pts", QColor("#10b981"), QColor("#0d1424")
            else:
                msg, bg_c, fg_c = "¡Respuesta incorrecta!", QColor("#f43f5e"), QColor("#f1f5f9")
            tw = 420.0 * scale
            th = 62.0 * scale
            tr = QRectF((w - tw) / 2.0, h - th - 26.0 * scale, tw, th)
            painter.setBrush(bg_c)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRoundedRect(tr, th / 2.0, th / 2.0)
            tf = QFont()
            tf.setPixelSize(int(26 * scale))
            tf.setWeight(QFont.Weight.ExtraBold)
            painter.setFont(tf)
            painter.setPen(fg_c)
            painter.drawText(tr, Qt.AlignmentFlag.AlignCenter, msg)

        if state.phase == "paused":
            painter.fillRect(rect, QColor(13, 20, 36, 175))
            pf = QFont()
            pf.setPixelSize(int(58 * scale))
            pf.setWeight(QFont.Weight.ExtraBold)
            painter.setFont(pf)
            painter.setPen(QColor("#f5b82e"))
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, "PAUSADO")

        painter.end()


class OaxacaCanvasWidget(QWidget):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._state: OaxacaState | None = None

    def set_state(self, state: OaxacaState) -> None:
        self._state = state
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        rect = QRectF(self.rect())
        painter.fillRect(rect, QColor("#0a1614"))
        if self._state is not None:
            w, h = rect.width(), rect.height()
            safe_top = max(24.0, h * 0.06)
            safe_bottom = max(32.0, h * 0.08)
            safe_side = max(24.0, w * 0.04)
            paint_oaxaca_scene(
                painter,
                rect,
                self._state,
                draw_background=True,
                draw_pointers=True,
                safe_top=safe_top,
                safe_bottom=safe_bottom,
                safe_side=safe_side,
            )
            if self._state.phase == "paused":
                painter.fillRect(rect, QColor(13, 20, 36, 170))
                pf = QFont()
                pf.setPixelSize(int(max(36.0, min(w, h) * 0.08)))
                pf.setWeight(QFont.Weight.ExtraBold)
                painter.setFont(pf)
                painter.setPen(QColor("#f5b82e"))
                painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, "PAUSADO")
        painter.end()


class OaxacaStatusCanvas(QWidget):
    start_requested = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setMouseTracking(True)
        self._state: OaxacaState | None = None
        self._hands: list[TrackedHand] = []
        self._mouse_pointer: NormalizedPoint | None = None
        self._start_dwell_progress = 0.0
        self._start_btn_rect = QRectF()
        self._btn_hovered = False

    def set_state(
        self,
        state: OaxacaState,
        hands: list[TrackedHand],
        mouse_pointer: NormalizedPoint | None,
        start_dwell_progress: float,
    ) -> None:
        self._state = state
        self._hands = hands
        self._mouse_pointer = mouse_pointer
        self._start_dwell_progress = start_dwell_progress
        self.update()

    def is_point_on_start_button(self, point: NormalizedPoint) -> bool:
        if self._state is None or self._state.phase != "idle" or self._start_btn_rect.isEmpty():
            return False
        px = point.x * self.width()
        py = point.y * self.height()
        return self._start_btn_rect.adjusted(-12.0, -12.0, 12.0, 12.0).contains(QPointF(px, py))

    def mouseMoveEvent(self, event) -> None:
        if self._state is not None and self._state.phase == "idle" and not self._start_btn_rect.isEmpty():
            hovered = self._start_btn_rect.contains(event.position())
            if hovered != self._btn_hovered:
                self._btn_hovered = hovered
                self.setCursor(Qt.CursorShape.PointingHandCursor if hovered else Qt.CursorShape.ArrowCursor)
                self.update()
        elif self._btn_hovered:
            self._btn_hovered = False
            self.setCursor(Qt.CursorShape.ArrowCursor)
            self.update()

    def mousePressEvent(self, event) -> None:
        if (
            event.button() == Qt.MouseButton.LeftButton
            and self._state is not None
            and self._state.phase == "idle"
            and self._start_btn_rect.contains(event.position())
        ):
            self.start_requested.emit()
            return
        super().mousePressEvent(event)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect())
        grad = QLinearGradient(0.0, 0.0, 0.0, rect.height())
        grad.setColorAt(0.0, QColor("#0a1614"))
        grad.setColorAt(1.0, QColor("#0d1424"))
        painter.fillRect(rect, grad)

        state = self._state
        if state is None:
            self._start_btn_rect = QRectF()
            painter.end()
            return

        w, h = rect.width(), rect.height()
        scale = max(0.65, min(1.3, min(w / 1280.0, h / 720.0)))
        card_w = min(w * 0.8, 860.0)
        pad_x = 48.0 * scale
        pad_y = 36.0 * scale
        inner_w = max(200.0, card_w - pad_x * 2.0)

        if state.phase == "idle":
            badge = "MODO 2 MANOS"
            title = "Atrapa lo de Oaxaca"
            sub = f"Atrapa los alimentos tradicionales (+10 pts) y evita la comida chatarra (-10 pts)\n{state.duration_sec}s  •  Velocidad {SPEED_LABELS.get(state.speed, state.speed)}"
            footer = "Listo para jugar"
            stats = None
        else:
            badge = "¡TIEMPO TERMINADO!"
            title = f"{state.score} pts"
            sub = "Atrapa lo de Oaxaca"
            footer = ""
            stats = [
                (str(state.hits), "Aciertos"),
                (str(state.misses), "Errores"),
                (f"x{state.best_combo}", "Mejor racha"),
            ]

        bf = QFont()
        bf.setPixelSize(int(14 * scale))
        bf.setWeight(QFont.Weight.ExtraBold)
        badge_h = 36.0 * scale

        tf = QFont()
        tf.setPixelSize(int((54 if stats else 44) * scale))
        tf.setWeight(QFont.Weight.ExtraBold)
        title_h = max(56.0 * scale, QFontMetricsF(tf).boundingRect(QRectF(0.0, 0.0, inner_w, h * 0.3), Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, title).height() + 12.0 * scale)

        stats_h = 96.0 * scale if stats else 0.0

        sf = QFont()
        sf.setPixelSize(int(19 * scale))
        sub_h = max(40.0 * scale, QFontMetricsF(sf).boundingRect(QRectF(0.0, 0.0, inner_w, h * 0.25), Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, sub).height() + 10.0 * scale)

        btn_h = 50.0 * scale if footer else 0.0
        gap_sm = 20.0 * scale
        gap_md = 28.0 * scale

        content_h = badge_h + gap_md + title_h + gap_sm + sub_h
        if stats:
            content_h += gap_sm + stats_h
        if footer:
            content_h += gap_md + btn_h

        card_h = max(min(h * 0.68, 460.0), content_h + pad_y * 2.0)
        card_h = min(card_h, h * 0.88)
        cr = QRectF((w - card_w) / 2.0, (h - card_h) / 2.0, card_w, card_h)

        painter.setBrush(QColor("#141d31"))
        painter.setPen(QPen(QColor(255, 255, 255, 24), 1.5))
        painter.drawRoundedRect(cr, 24.0, 24.0)

        cur_y = cr.y() + max(pad_y, (card_h - content_h) / 2.0)

        painter.setFont(bf)
        bw = 230.0 * scale
        br = QRectF(cr.center().x() - bw / 2.0, cur_y, bw, badge_h)
        painter.setBrush(QColor(245, 184, 46, 32))
        painter.setPen(QPen(QColor(245, 184, 46, 140), 1.4))
        painter.drawRoundedRect(br, badge_h / 2.0, badge_h / 2.0)
        painter.setPen(QColor("#f5b82e"))
        painter.drawText(br, Qt.AlignmentFlag.AlignCenter, badge)
        cur_y = br.bottom() + gap_md

        painter.setFont(tf)
        painter.setPen(QColor("#f1f5f9"))
        tr = QRectF(cr.x() + pad_x, cur_y, inner_w, title_h)
        painter.drawText(tr, Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, title)
        cur_y = tr.bottom() + gap_sm

        if stats:
            gap = 20.0 * scale
            sw = (inner_w - 40.0 * scale - gap * 2.0) / 3.0
            sx = cr.x() + pad_x + 20.0 * scale
            colors = ("#34d399", "#fb7185", "#f5b82e")
            for idx, (val, lbl) in enumerate(stats):
                sr = QRectF(sx, cur_y, sw, stats_h)
                painter.setBrush(QColor("#0d1424"))
                painter.setPen(QPen(QColor(255, 255, 255, 22), 1.2))
                painter.drawRoundedRect(sr, 16.0, 16.0)
                vf = QFont()
                vf.setPixelSize(int(30 * scale))
                vf.setWeight(QFont.Weight.ExtraBold)
                painter.setFont(vf)
                painter.setPen(QColor(colors[idx]))
                painter.drawText(QRectF(sr.x(), sr.y() + 14.0 * scale, sr.width(), 42.0 * scale), Qt.AlignmentFlag.AlignCenter, val)
                lf = QFont()
                lf.setPixelSize(int(14 * scale))
                lf.setWeight(QFont.Weight.DemiBold)
                painter.setFont(lf)
                painter.setPen(QColor("#94a3b8"))
                painter.drawText(QRectF(sr.x(), sr.y() + 56.0 * scale, sr.width(), 28.0 * scale), Qt.AlignmentFlag.AlignCenter, lbl)
                sx += sw + gap
            cur_y += stats_h + gap_sm

        painter.setFont(sf)
        painter.setPen(QColor("#94a3b8"))
        sr = QRectF(cr.x() + pad_x, cur_y, inner_w, sub_h)
        painter.drawText(sr, Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, sub)
        cur_y = sr.bottom() + gap_md

        if footer:
            fw = min(inner_w, 290.0 * scale)
            fr = QRectF(cr.center().x() - fw / 2.0, cur_y, fw, btn_h)
            self._start_btn_rect = fr
            _draw_start_button(painter, fr, footer, scale, self._btn_hovered, self._start_dwell_progress)
            if self._hands:
                for hand in self._hands:
                    _draw_projector_pointer(
                        painter,
                        rect,
                        hand.pointer,
                        HAND_COLORS[hand.slot % len(HAND_COLORS)],
                        self._start_dwell_progress,
                        True,
                        f"M{hand.slot + 1}",
                    )
            elif self._mouse_pointer is not None:
                _draw_projector_pointer(
                    painter,
                    rect,
                    self._mouse_pointer,
                    "#f5b82e",
                    self._start_dwell_progress,
                    True,
                    None,
                )
        else:
            self._start_btn_rect = QRectF()

        painter.end()


class OaxacaProjectorWidget(QWidget):
    start_requested = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._stack = QStackedWidget(self)
        self._status_canvas = OaxacaStatusCanvas(self)
        self._status_canvas.start_requested.connect(self.start_requested)

        active_page = QWidget(self)
        active_layout = QVBoxLayout(active_page)
        active_layout.setContentsMargins(0, 0, 0, 0)
        active_layout.setSpacing(0)

        hud_bar = QFrame(active_page)
        hud_bar.setStyleSheet("background-color: #0d1424; border-bottom: 1px solid rgba(255,255,255,0.08);")
        hud_layout = QHBoxLayout(hud_bar)
        hud_layout.setContentsMargins(24, 12, 160, 12)
        hud_layout.setSpacing(14)

        self._time_label = QLabel("60s")
        self._score_label = QLabel("Puntaje: 0")
        self._combo_label = QLabel("Racha: x0")
        for lbl in (self._time_label, self._score_label, self._combo_label):
            lbl.setStyleSheet(
                "background-color: #141d31; border: 1px solid rgba(255,255,255,0.12);"
                "border-radius: 12px; color: #f1f5f9; font-size: 18px; font-weight: 800; padding: 8px 18px;"
            )
        hud_layout.addWidget(self._time_label)
        hud_layout.addWidget(self._score_label)
        hud_layout.addWidget(self._combo_label)
        hud_layout.addStretch(1)

        self._game_canvas = OaxacaCanvasWidget(active_page)
        active_layout.addWidget(hud_bar, 0)
        active_layout.addWidget(self._game_canvas, 1)

        self._stack.addWidget(self._status_canvas)
        self._stack.addWidget(active_page)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._stack)

    def is_point_on_start_button(self, point: NormalizedPoint) -> bool:
        if self._stack.currentIndex() != 0:
            return False
        return self._status_canvas.is_point_on_start_button(point)

    def set_state(
        self,
        state: OaxacaState,
        hands: list[TrackedHand],
        mouse_pointer: NormalizedPoint | None,
        start_dwell_progress: float,
    ) -> None:
        if state.phase in ("idle", "finished"):
            self._status_canvas.set_state(state, hands, mouse_pointer, start_dwell_progress)
            self._stack.setCurrentIndex(0)
            return
        self._stack.setCurrentIndex(1)
        secs = math.ceil(max(0.0, state.time_left_sec))
        self._time_label.setText(f"{secs}s")
        urgent = state.time_left_sec <= 10.0 and state.phase == "playing"
        self._time_label.setStyleSheet(
            f"background-color: {'rgba(244,63,94,0.22)' if urgent else '#141d31'};"
            f"border: 1px solid {'#f43f5e' if urgent else 'rgba(255,255,255,0.12)'};"
            f"border-radius: 12px; color: {'#fda4af' if urgent else '#f1f5f9'};"
            "font-size: 18px; font-weight: 800; padding: 8px 18px;"
        )
        self._score_label.setText(f"Puntaje: {state.score}")
        hot = state.combo >= 3
        self._combo_label.setText(f"Racha: x{state.combo}")
        self._combo_label.setStyleSheet(
            f"background-color: {'rgba(245,184,46,0.2)' if hot else '#141d31'};"
            f"border: 1px solid {'#f5b82e' if hot else 'rgba(255,255,255,0.12)'};"
            f"border-radius: 12px; color: {'#f5b82e' if hot else '#f1f5f9'};"
            "font-size: 18px; font-weight: 800; padding: 8px 18px;"
        )
        self._game_canvas.set_state(state)


class ProjectorWindow(QWidget):
    visibility_changed = Signal(bool)
    start_requested = Signal()
    space_pressed = Signal()
    next_question_requested = Signal()
    reset_requested = Signal()

    def __init__(self) -> None:
        super().__init__(None, Qt.WindowType.Window)
        self.setObjectName("rootWindow")
        self.setWindowTitle("PlayMap Local — Proyector")
        self.resize(1280, 720)
        self.setStyleSheet("background-color: #0d1424;")

        self._stack = QStackedWidget(self)
        self._quiz_view = QuizProjectorCanvas(self)
        self._quiz_view.start_requested.connect(self.start_requested)
        self._oaxaca_view = OaxacaProjectorWidget(self)
        self._oaxaca_view.start_requested.connect(self.start_requested)
        self._stack.addWidget(self._quiz_view)
        self._stack.addWidget(self._oaxaca_view)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._stack)

        self._fs_btn = QPushButton("Pantalla completa", self)
        self._fs_btn.setProperty("variant", "secondary")
        self._fs_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._fs_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._fs_btn.clicked.connect(self.toggle_fullscreen)
        self._fs_btn.setFixedHeight(34)
        self._fs_btn.setStyleSheet(
            "background-color: rgba(20,29,49,0.88); color: #f1f5f9;"
            "border: 1px solid rgba(255,255,255,0.18); border-radius: 9px;"
            "padding: 4px 12px; font-size: 12px; font-weight: 700;"
        )

        QShortcut(QKeySequence("F11"), self, activated=self.toggle_fullscreen)
        QShortcut(QKeySequence("Escape"), self, activated=self._exit_fullscreen)
        QShortcut(QKeySequence(Qt.Key.Key_Space), self, activated=self.space_pressed.emit)
        QShortcut(QKeySequence(Qt.Key.Key_Return), self, activated=self.start_requested.emit)
        QShortcut(QKeySequence(Qt.Key.Key_Enter), self, activated=self.start_requested.emit)
        QShortcut(QKeySequence(Qt.Key.Key_Right), self, activated=self.next_question_requested.emit)
        QShortcut(QKeySequence("R"), self, activated=self.reset_requested.emit)

    def _reposition_fs_button(self) -> None:
        self._fs_btn.adjustSize()
        self._fs_btn.move(max(12, self.width() - self._fs_btn.width() - 16), 14)
        self._fs_btn.raise_()

    def _exit_fullscreen(self) -> None:
        if self.isFullScreen():
            self.showNormal()
            self._fs_btn.setText("Pantalla completa")

    def toggle_fullscreen(self) -> None:
        if self.isFullScreen():
            self.showNormal()
            self._fs_btn.setText("Pantalla completa")
        else:
            self.showFullScreen()
            self._fs_btn.setText("Salir pantalla completa")

    def open_on_screen(self, screen: QScreen | None, fullscreen: bool = True) -> None:
        if screen is not None:
            geo = screen.geometry()
            if fullscreen:
                self.setGeometry(geo)
            else:
                avail = screen.availableGeometry()
                w = min(1200, max(800, avail.width() - 80))
                h = min(700, max(500, avail.height() - 80))
                self.setGeometry(
                    avail.x() + (avail.width() - w) // 2,
                    avail.y() + (avail.height() - h) // 2,
                    w,
                    h,
                )
            handle = self.windowHandle()
            if handle is not None:
                handle.setScreen(screen)
        if fullscreen:
            self.showFullScreen()
            self._fs_btn.setText("Salir pantalla completa")
        else:
            self.showNormal()
            self._fs_btn.setText("Pantalla completa")
        self.raise_()
        self.activateWindow()
        self._reposition_fs_button()

    def is_point_on_start_button(self, mode: str, point: NormalizedPoint) -> bool:
        if mode == "oaxaca":
            return self._oaxaca_view.is_point_on_start_button(point)
        return self._quiz_view.is_point_on_start_button(point)

    def update_state(
        self,
        mode: str,
        quiz_state: GameState,
        oaxaca_state: OaxacaState,
        hands: list[TrackedHand],
        active_hand_slot: int | None,
        mouse_pointer: NormalizedPoint | None,
        start_dwell_progress: float = 0.0,
    ) -> None:
        if mode == "oaxaca":
            self._stack.setCurrentIndex(1)
            self._oaxaca_view.set_state(oaxaca_state, hands, mouse_pointer, start_dwell_progress)
        else:
            self._stack.setCurrentIndex(0)
            self._quiz_view.set_state(quiz_state, hands, active_hand_slot, mouse_pointer, start_dwell_progress)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._reposition_fs_button()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._reposition_fs_button()
        self.visibility_changed.emit(True)

    def hideEvent(self, event) -> None:
        super().hideEvent(event)
        self.visibility_changed.emit(False)

    def closeEvent(self, event) -> None:
        super().closeEvent(event)
        self.visibility_changed.emit(False)
