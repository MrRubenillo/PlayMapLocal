from collections.abc import Callable
import math
import random

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetricsF,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
)

from app.models import (
    OAXACA_BAD_ITEMS,
    OAXACA_GOOD_ITEMS,
    OaxacaFloatingText,
    OaxacaItem,
    OaxacaParticle,
    OaxacaPhase,
    OaxacaPointer,
    OaxacaSettings,
    OaxacaSpeed,
    OaxacaState,
)
from app.sprites import get_sprite_pixmap

SPEED_CONFIG: dict[OaxacaSpeed, tuple[float, float]] = {
    "slow": (0.16, 1.15),
    "normal": (0.24, 0.85),
    "fast": (0.34, 0.62),
}

HAND_POINTER_COLORS = ("#f5b82e", "#38bdf8")
HAND_POINTER_ACCENTS = ("#fde68a", "#bae6fd")


class OaxacaGameEngine:
    def __init__(
        self,
        settings: OaxacaSettings,
        on_good_catch: Callable[[], None],
        on_bad_catch: Callable[[], None],
        on_finish: Callable[[], None],
    ) -> None:
        self._phase: OaxacaPhase = "idle"
        self._duration_sec = settings.duration_sec
        self._time_left_sec = float(settings.duration_sec)
        self._speed: OaxacaSpeed = settings.speed
        self._score = 0
        self._combo = 0
        self._best_combo = 0
        self._hits = 0
        self._misses = 0
        self._items: list[OaxacaItem] = []
        self._floating_texts: list[OaxacaFloatingText] = []
        self._particles: list[OaxacaParticle] = []
        self._pointers: list[OaxacaPointer] = []
        self._spawn_timer = 0.0
        self._next_id = 1
        self._on_good_catch = on_good_catch
        self._on_bad_catch = on_bad_catch
        self._on_finish = on_finish

    def get_phase(self) -> OaxacaPhase:
        return self._phase

    def get_state(self) -> OaxacaState:
        return OaxacaState(
            phase=self._phase,
            time_left_sec=max(0.0, self._time_left_sec),
            duration_sec=self._duration_sec,
            speed=self._speed,
            score=self._score,
            combo=self._combo,
            best_combo=self._best_combo,
            hits=self._hits,
            misses=self._misses,
            items=[OaxacaItem(**vars(it)) for it in self._items],
            floating_texts=[OaxacaFloatingText(**vars(ft)) for ft in self._floating_texts],
            particles=[OaxacaParticle(**vars(p)) for p in self._particles],
            pointers=[OaxacaPointer(slot=ptr.slot, x=ptr.x, y=ptr.y) for ptr in self._pointers],
        )

    def update_settings(self, settings: OaxacaSettings) -> None:
        self._duration_sec = settings.duration_sec
        self._speed = settings.speed
        if self._phase == "idle":
            self._time_left_sec = float(settings.duration_sec)

    def start(self) -> None:
        self._phase = "playing"
        self._time_left_sec = float(self._duration_sec)
        self._score = 0
        self._combo = 0
        self._best_combo = 0
        self._hits = 0
        self._misses = 0
        self._items.clear()
        self._floating_texts.clear()
        self._particles.clear()
        self._spawn_timer = 0.25

    def pause(self) -> None:
        if self._phase == "playing":
            self._phase = "paused"

    def toggle_pause(self) -> None:
        if self._phase == "playing":
            self._phase = "paused"
        elif self._phase == "paused":
            self._phase = "playing"

    def reset(self) -> None:
        self._phase = "idle"
        self._time_left_sec = float(self._duration_sec)
        self._score = 0
        self._combo = 0
        self._best_combo = 0
        self._hits = 0
        self._misses = 0
        self._items.clear()
        self._floating_texts.clear()
        self._particles.clear()
        self._spawn_timer = 0.0

    def _spawn_item(self, speed_mult: float) -> None:
        is_good = random.random() < 0.65
        pool = OAXACA_GOOD_ITEMS if is_good else OAXACA_BAD_ITEMS
        entry = random.choice(pool)
        base_vy, _ = SPEED_CONFIG[self._speed]
        variance = 0.88 + random.random() * 0.28
        self._items.append(
            OaxacaItem(
                id=self._next_id,
                sprite_id=entry.sprite_id,
                label=entry.label,
                is_good=is_good,
                x=0.08 + random.random() * 0.84,
                y=-0.04,
                radius=0.052,
                vy=base_vy * speed_mult * variance,
            )
        )
        self._next_id += 1

    def _spawn_feedback_burst(self, x: float, y: float, is_good: bool) -> None:
        self._floating_texts.append(
            OaxacaFloatingText(
                id=self._next_id,
                text="+10" if is_good else "-10",
                x=x,
                y=y,
                is_good=is_good,
                age=0.0,
                max_age=0.85,
            )
        )
        self._next_id += 1

        palette = (
            ("#10b981", "#34d399", "#f5b82e", "#fde68a")
            if is_good
            else ("#f43f5e", "#fb7185", "#fca5a5", "#e11d48")
        )
        count = 12
        for i in range(count):
            angle = (math.tau * i) / count + (random.random() - 0.5) * 0.35
            spd = 0.12 + random.random() * 0.2
            self._particles.append(
                OaxacaParticle(
                    x=x,
                    y=y,
                    vx=math.cos(angle) * spd,
                    vy=math.sin(angle) * spd - 0.06,
                    color=palette[i % len(palette)],
                    radius=0.008 + random.random() * 0.006,
                    age=0.0,
                    max_age=0.6,
                )
            )

    def step(self, dt: float, pointers: list[OaxacaPointer]) -> bool:
        self._pointers = [OaxacaPointer(slot=p.slot, x=p.x, y=p.y) for p in pointers]
        prev_phase = self._phase
        if self._phase != "playing":
            return False

        self._time_left_sec -= dt
        if self._time_left_sec <= 0.0:
            self._time_left_sec = 0.0
            self._phase = "finished"
            self._items.clear()
            self._on_finish()
            return prev_phase != self._phase

        elapsed = self._duration_sec - self._time_left_sec
        progress = min(1.0, max(0.0, elapsed / self._duration_sec)) if self._duration_sec > 0 else 0.0
        speed_mult = 1.0 + 0.45 * progress
        interval_mult = 1.0 - 0.28 * progress
        _, spawn_interval = SPEED_CONFIG[self._speed]

        self._spawn_timer -= dt
        if self._spawn_timer <= 0.0:
            self._spawn_item(speed_mult)
            self._spawn_timer = spawn_interval * interval_mult

        aspect = 16.0 / 9.0
        surviving: list[OaxacaItem] = []
        for item in self._items:
            item.y += item.vy * dt
            if item.y > 1.15:
                continue
            caught = False
            for ptr in pointers:
                dx = (item.x - ptr.x) * aspect
                dy = item.y - ptr.y
                hit_dist = item.radius + 0.05
                if dx * dx + dy * dy <= hit_dist * hit_dist:
                    caught = True
                    break
            if caught:
                if item.is_good:
                    self._score += 10
                    self._hits += 1
                    self._combo += 1
                    if self._combo > self._best_combo:
                        self._best_combo = self._combo
                    self._spawn_feedback_burst(item.x, item.y, True)
                    self._on_good_catch()
                else:
                    self._score -= 10
                    self._misses += 1
                    self._combo = 0
                    self._spawn_feedback_burst(item.x, item.y, False)
                    self._on_bad_catch()
            else:
                surviving.append(item)
        self._items = surviving

        next_texts: list[OaxacaFloatingText] = []
        for ft in self._floating_texts:
            ft.age += dt
            ft.y -= 0.14 * dt
            if ft.age < ft.max_age:
                next_texts.append(ft)
        self._floating_texts = next_texts

        next_particles: list[OaxacaParticle] = []
        for p in self._particles:
            p.age += dt
            p.x += p.vx * dt
            p.y += p.vy * dt
            p.vy += 0.48 * dt
            if p.age < p.max_age:
                next_particles.append(p)
        self._particles = next_particles

        return False


def _draw_background(painter: QPainter, rect: QRectF) -> None:
    x, y, w, h = rect.x(), rect.y(), rect.width(), rect.height()
    sky = QLinearGradient(x, y, x, y + h)
    sky.setColorAt(0.0, QColor("#0a1614"))
    sky.setColorAt(0.55, QColor("#0f231e"))
    sky.setColorAt(1.0, QColor("#0d1424"))
    painter.fillRect(rect, sky)

    warm = QRadialGradient(QPointF(x + w * 0.5, y + h * 0.12), w * 0.55)
    warm.setColorAt(0.0, QColor(245, 184, 46, 22))
    warm.setColorAt(1.0, QColor(245, 184, 46, 0))
    painter.fillRect(rect, warm)

    forest = QRadialGradient(QPointF(x + w * 0.2, y + h * 0.85), w * 0.5)
    forest.setColorAt(0.0, QColor(16, 185, 129, 32))
    forest.setColorAt(1.0, QColor(16, 185, 129, 0))
    painter.fillRect(rect, forest)

    painter.setPen(QPen(QColor(255, 255, 255, 10), 1.0))
    step = max(24.0, h / 10.0)
    cy = y + step
    while cy < y + h:
        painter.drawLine(QPointF(x, cy), QPointF(x + w, cy))
        cy += step

    hill1 = QPainterPath()
    hill1.moveTo(x, y + h)
    hill1.quadTo(x + w * 0.2, y + h * 0.83, x + w * 0.45, y + h * 0.91)
    hill1.quadTo(x + w * 0.72, y + h * 0.8, x + w, y + h * 0.9)
    hill1.lineTo(x + w, y + h)
    hill1.closeSubpath()
    painter.fillPath(hill1, QColor(10, 22, 19, 170))

    hill2 = QPainterPath()
    hill2.moveTo(x, y + h)
    hill2.quadTo(x + w * 0.34, y + h * 0.9, x + w * 0.62, y + h * 0.95)
    hill2.quadTo(x + w * 0.86, y + h * 0.87, x + w, y + h * 0.96)
    hill2.lineTo(x + w, y + h)
    hill2.closeSubpath()
    painter.fillPath(hill2, QColor(13, 20, 36, 185))


def _draw_item(
    painter: QPainter,
    bounds: QRectF,
    unit: float,
    full_rect: QRectF,
    item: OaxacaItem,
) -> None:
    r = item.radius * unit
    px = bounds.x() + item.x * bounds.width()
    py = bounds.y() + item.y * bounds.height()

    painter.save()
    glow_color = QColor(16, 185, 129, 55) if item.is_good else QColor(244, 63, 94, 55)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(glow_color)
    painter.drawEllipse(QPointF(px, py), r * 1.16, r * 1.16)

    border_color = QColor("#10b981") if item.is_good else QColor("#f43f5e")
    painter.setBrush(QColor("#141d31"))
    painter.setPen(QPen(border_color, max(2.5, r * 0.085)))
    painter.drawEllipse(QPointF(px, py), r, r)

    if item.is_good:
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(245, 184, 46, 145), max(1.0, r * 0.03)))
        painter.drawEllipse(QPointF(px, py), r * 0.86, r * 0.86)

    sprite_size = max(16, int(round(r * 1.48)))
    pixmap = get_sprite_pixmap(item.sprite_id, sprite_size)
    if not pixmap.isNull():
        painter.drawPixmap(
            QRectF(px - sprite_size / 2.0, py - sprite_size / 2.0, sprite_size, sprite_size),
            pixmap,
            QRectF(pixmap.rect()),
        )

    font = QFont()
    font.setPixelSize(max(11, int(round(r * 0.31))))
    font.setWeight(QFont.Weight.Bold)
    painter.setFont(font)
    metrics = QFontMetricsF(font)
    text_w = metrics.horizontalAdvance(item.label)
    pill_w = text_w + 18.0
    pill_h = font.pixelSize() + 10.0
    min_x = full_rect.x() + pill_w / 2.0 + 8.0
    max_x = full_rect.right() - pill_w / 2.0 - 8.0
    pill_cx = max(min_x, min(max_x, px))
    pill_y = py + r - pill_h * 0.22
    pill_rect = QRectF(pill_cx - pill_w / 2.0, pill_y, pill_w, pill_h)

    pill_border = QColor(16, 185, 129, 155) if item.is_good else QColor(244, 63, 94, 155)
    painter.setBrush(QColor("#0d1424"))
    painter.setPen(QPen(pill_border, 1.4))
    painter.drawRoundedRect(pill_rect, pill_h / 2.0, pill_h / 2.0)

    painter.setPen(QColor("#f1f5f9"))
    painter.drawText(pill_rect, Qt.AlignmentFlag.AlignCenter, item.label)
    painter.restore()


def _draw_pointer(painter: QPainter, bounds: QRectF, unit: float, ptr: OaxacaPointer) -> None:
    px = bounds.x() + ptr.x * bounds.width()
    py = bounds.y() + ptr.y * bounds.height()
    color = QColor(HAND_POINTER_COLORS[ptr.slot % len(HAND_POINTER_COLORS)])
    accent = QColor(HAND_POINTER_ACCENTS[ptr.slot % len(HAND_POINTER_ACCENTS)])
    r = max(22.0, unit * 0.044)

    painter.save()
    glow = QColor(color)
    glow.setAlpha(60)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(glow)
    painter.drawEllipse(QPointF(px, py), r * 1.24, r * 1.24)

    painter.setBrush(QColor(13, 20, 36, 95))
    painter.setPen(QPen(color, 3.5))
    painter.drawEllipse(QPointF(px, py), r, r)

    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(accent)
    painter.drawEllipse(QPointF(px, py), r * 0.28, r * 0.28)

    font = QFont()
    font.setPixelSize(max(11, int(round(r * 0.42))))
    font.setWeight(QFont.Weight.Bold)
    painter.setFont(font)
    painter.setPen(QColor("#f1f5f9"))
    label_rect = QRectF(px - 28.0, max(bounds.y() + 4.0, py - r - 24.0), 56.0, 20.0)
    painter.drawText(label_rect, Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignBottom, f"M{ptr.slot + 1}")
    painter.restore()


def paint_oaxaca_scene(
    painter: QPainter,
    rect: QRectF,
    state: OaxacaState,
    draw_background: bool,
    draw_pointers: bool,
    safe_top: float = 0.0,
    safe_bottom: float = 0.0,
    safe_side: float = 0.0,
) -> None:
    if rect.width() <= 1.0 or rect.height() <= 1.0:
        return

    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

    if draw_background:
        _draw_background(painter, rect)

    avail_w = max(1.0, rect.width() - safe_side * 2.0)
    avail_h = max(1.0, rect.height() - safe_top - safe_bottom)
    bounds = QRectF(rect.x() + safe_side, rect.y() + safe_top, avail_w, avail_h)
    unit = min(avail_w / (16.0 / 9.0), avail_h)

    painter.setClipRect(rect)
    for item in state.items:
        _draw_item(painter, bounds, unit, rect, item)

    for p in state.particles:
        alpha = max(0.0, 1.0 - p.age / p.max_age)
        c = QColor(p.color)
        c.setAlphaF(alpha)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(c)
        pr = max(2.0, p.radius * unit * alpha)
        painter.drawEllipse(
            QPointF(bounds.x() + p.x * bounds.width(), bounds.y() + p.y * bounds.height()),
            pr,
            pr,
        )

    for ft in state.floating_texts:
        alpha = max(0.0, 1.0 - ft.age / ft.max_age)
        scale = 1.0 + 0.3 * (1.0 - alpha)
        font = QFont()
        font.setPixelSize(int(round(max(22.0, unit * 0.048) * scale)))
        font.setWeight(QFont.Weight.ExtraBold)
        painter.setFont(font)
        tx = bounds.x() + ft.x * bounds.width()
        ty = bounds.y() + ft.y * bounds.height()
        text_rect = QRectF(tx - 80.0, ty - 30.0, 160.0, 60.0)
        outline = QColor(13, 20, 36, int(230 * alpha))
        painter.setPen(outline)
        painter.drawText(text_rect.translated(2.0, 2.0), Qt.AlignmentFlag.AlignCenter, ft.text)
        fill = QColor("#34d399") if ft.is_good else QColor("#fb7185")
        fill.setAlphaF(alpha)
        painter.setPen(fill)
        painter.drawText(text_rect, Qt.AlignmentFlag.AlignCenter, ft.text)

    if draw_pointers:
        for ptr in state.pointers:
            _draw_pointer(painter, bounds, unit, ptr)

    painter.restore()
