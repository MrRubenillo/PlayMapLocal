from dataclasses import dataclass
import math
from pathlib import Path
import sys
import threading
import time
from typing import Literal

import cv2
import mediapipe as mp
from mediapipe.tasks.python import BaseOptions
from mediapipe.tasks.python.vision import (
    HandLandmarker,
    HandLandmarkerOptions,
    RunningMode,
)
import numpy as np
from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QImage

try:
    import pyrealsense2 as rs
except ImportError:
    rs = None

from app.models import NormalizedPoint, TrackedHand
from app.paths import resource_path

DEFAULT_MODEL_PATH = resource_path("assets", "models", "hand_landmarker.task")
PALM_INDICES = (0, 5, 9, 17)
CAPTURE_WIDTH = 1280
CAPTURE_HEIGHT = 720
RS_DEPTH_WIDTH = 640
RS_DEPTH_HEIGHT = 480
CAPTURE_FPS = 30
DETECT_WIDTH = 320
DETECT_HEIGHT = 180
PREVIEW_INTERVAL_NS = 33_333_333


@dataclass(frozen=True)
class CameraDevice:
    backend: Literal["realsense", "opencv"]
    device_id: str | int
    label: str


def _is_realsense_name(name: str) -> bool:
    return "realsense" in name.lower()


def _probe_opencv_index(index: int, backend: int | None = None) -> bool:
    cap = None
    try:
        cap = cv2.VideoCapture(index, backend) if backend is not None else cv2.VideoCapture(index)
        if not cap.isOpened():
            return False
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        return bool(cap.grab())
    except Exception:
        return False
    finally:
        if cap is not None:
            try:
                cap.release()
            except Exception:
                pass


def list_cameras() -> list[CameraDevice]:
    devices: list[CameraDevice] = []

    if rs is not None:
        try:
            ctx = rs.context()
            for dev in ctx.query_devices():
                try:
                    name = str(dev.get_info(rs.camera_info.name)).strip()
                except Exception:
                    name = "Intel RealSense"
                try:
                    serial = str(dev.get_info(rs.camera_info.serial_number)).strip()
                except Exception:
                    serial = ""
                devices.append(
                    CameraDevice(
                        backend="realsense",
                        device_id=serial,
                        label=f"{name} (Profundidad)",
                    )
                )
        except Exception:
            pass

    if sys.platform.startswith("linux"):
        v4l_dir = Path("/sys/class/video4linux")
        entries: list[tuple[int, str]] = []
        if v4l_dir.exists():
            for node in v4l_dir.iterdir():
                suffix = node.name.removeprefix("video")
                if not node.name.startswith("video") or not suffix.isdigit():
                    continue
                idx = int(suffix)
                name_file = node / "name"
                try:
                    name = name_file.read_text(encoding="utf-8", errors="ignore").strip()
                except OSError:
                    name = f"Cámara {idx}"
                entries.append((idx, name))
            entries.sort(key=lambda item: item[0])
        for idx, name in entries:
            if _is_realsense_name(name):
                continue
            if _probe_opencv_index(idx, cv2.CAP_V4L2):
                devices.append(
                    CameraDevice(
                        backend="opencv",
                        device_id=idx,
                        label=f"{name} (Cámara {idx})",
                    )
                )
    else:
        described: list[tuple[int, str]] = []
        try:
            from PySide6.QtMultimedia import QMediaDevices

            for idx, info in enumerate(QMediaDevices.videoInputs()):
                described.append((idx, info.description().strip() or f"Cámara {idx}"))
        except Exception:
            described = []

        if described:
            backend = cv2.CAP_DSHOW if sys.platform.startswith("win") else None
            for idx, name in described:
                if _is_realsense_name(name):
                    continue
                if _probe_opencv_index(idx, backend):
                    devices.append(
                        CameraDevice(
                            backend="opencv",
                            device_id=idx,
                            label=f"{name} (Cámara {idx})",
                        )
                    )
        else:
            backend = cv2.CAP_DSHOW if sys.platform.startswith("win") else None
            for idx in range(6):
                if _probe_opencv_index(idx, backend):
                    devices.append(
                        CameraDevice(
                            backend="opencv",
                            device_id=idx,
                            label=f"Cámara {idx}",
                        )
                    )

    return devices


def _distance_sq(a: NormalizedPoint, b: NormalizedPoint) -> float:
    dx = a.x - b.x
    dy = a.y - b.y
    return dx * dx + dy * dy


class VisionWorker(QThread):
    hands_ready = Signal(object)
    preview_ready = Signal(QImage)
    status_changed = Signal(str)
    error_occurred = Signal(str)

    def __init__(
        self,
        device: CameraDevice | None = None,
        depth_filter_enabled: bool = True,
        max_depth_meters: float = 2.2,
        model_path: Path | None = None,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._device = device or CameraDevice(backend="opencv", device_id=0, label="Cámara 0")
        self._model_path = model_path or DEFAULT_MODEL_PATH
        self._running = False
        self._ema_base = 0.6
        self._smoothed: list[NormalizedPoint | None] = [None, None]
        self._last_timestamp_ms = 0
        self._preview_lock = threading.Lock()
        self._preview_pending = False
        self._depth_lock = threading.Lock()
        self._depth_filter_enabled = depth_filter_enabled
        self._max_depth_meters = max(0.8, min(4.0, float(max_depth_meters)))

    def stop(self) -> None:
        self._running = False
        self.wait(2500)

    def ack_preview(self) -> None:
        with self._preview_lock:
            self._preview_pending = False

    def set_depth_filter(self, enabled: bool, max_depth_meters: float) -> None:
        with self._depth_lock:
            self._depth_filter_enabled = bool(enabled)
            self._max_depth_meters = max(0.8, min(4.0, float(max_depth_meters)))

    def _get_depth_filter(self) -> tuple[bool, float]:
        with self._depth_lock:
            return self._depth_filter_enabled, self._max_depth_meters

    def _open_capture(self, camera_index: int) -> cv2.VideoCapture:
        if sys.platform.startswith("linux"):
            cap = cv2.VideoCapture(camera_index, cv2.CAP_V4L2)
            if not cap.isOpened():
                cap.release()
                cap = cv2.VideoCapture(camera_index)
        elif sys.platform.startswith("win"):
            cap = cv2.VideoCapture(camera_index, cv2.CAP_DSHOW)
            if not cap.isOpened():
                cap.release()
                cap = cv2.VideoCapture(camera_index)
        else:
            cap = cv2.VideoCapture(camera_index)

        if cap.isOpened():
            cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, CAPTURE_WIDTH)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, CAPTURE_HEIGHT)
            cap.set(cv2.CAP_PROP_FPS, CAPTURE_FPS)
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            if not cap.grab():
                cap.release()
                if sys.platform.startswith("linux"):
                    cap = cv2.VideoCapture(camera_index, cv2.CAP_V4L2)
                elif sys.platform.startswith("win"):
                    cap = cv2.VideoCapture(camera_index, cv2.CAP_DSHOW)
                else:
                    cap = cv2.VideoCapture(camera_index)
                if not cap.isOpened():
                    cap.release()
                    cap = cv2.VideoCapture(camera_index)
                if cap.isOpened():
                    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        return cap

    def _assign_slots(
        self, candidates: list[tuple[list[NormalizedPoint], NormalizedPoint]]
    ) -> list[tuple[int, list[NormalizedPoint], NormalizedPoint]]:
        prev0, prev1 = self._smoothed[0], self._smoothed[1]
        if len(candidates) == 1:
            lms, raw = candidates[0]
            if prev0 is not None and prev1 is not None:
                slot = 0 if _distance_sq(raw, prev0) <= _distance_sq(raw, prev1) else 1
                return [(slot, lms, raw)]
            if prev1 is not None and prev0 is None:
                return [(1, lms, raw)]
            return [(0, lms, raw)]

        lms0, raw0 = candidates[0]
        lms1, raw1 = candidates[1]

        if prev0 is not None and prev1 is not None:
            direct = _distance_sq(raw0, prev0) + _distance_sq(raw1, prev1)
            swapped = _distance_sq(raw0, prev1) + _distance_sq(raw1, prev0)
            if swapped < direct:
                return [(0, lms1, raw1), (1, lms0, raw0)]
            return [(0, lms0, raw0), (1, lms1, raw1)]

        if prev0 is not None and prev1 is None:
            if _distance_sq(raw1, prev0) < _distance_sq(raw0, prev0):
                return [(0, lms1, raw1), (1, lms0, raw0)]
            return [(0, lms0, raw0), (1, lms1, raw1)]

        if prev1 is not None and prev0 is None:
            if _distance_sq(raw0, prev1) < _distance_sq(raw1, prev1):
                return [(0, lms1, raw1), (1, lms0, raw0)]
            return [(0, lms0, raw0), (1, lms1, raw1)]

        if raw0.x <= raw1.x:
            return [(0, lms0, raw0), (1, lms1, raw1)]
        return [(0, lms1, raw1), (1, lms0, raw0)]

    def _smooth_hands(self, raw_hands: list) -> list[TrackedHand]:
        if not raw_hands:
            self._smoothed = [None, None]
            return []

        candidates: list[tuple[list[NormalizedPoint], NormalizedPoint]] = []
        for lm_list in raw_hands[:2]:
            landmarks = [
                NormalizedPoint(
                    x=max(0.0, min(1.0, float(lm.x))),
                    y=max(0.0, min(1.0, float(lm.y))),
                )
                for lm in lm_list
            ]
            sx = sum(landmarks[i].x for i in PALM_INDICES) / len(PALM_INDICES)
            sy = sum(landmarks[i].y for i in PALM_INDICES) / len(PALM_INDICES)
            candidates.append((landmarks, NormalizedPoint(x=sx, y=sy)))

        assigned = self._assign_slots(candidates)
        used_slots: set[int] = set()
        tracked: list[TrackedHand] = []

        for slot, landmarks, raw in assigned:
            used_slots.add(slot)
            prev = self._smoothed[slot]
            if prev is not None:
                dist = math.hypot(raw.x - prev.x, raw.y - prev.y)
                if dist < 0.015:
                    alpha = 0.45
                elif dist > 0.08:
                    alpha = 0.85
                else:
                    ratio = (dist - 0.015) / 0.065
                    alpha = self._ema_base + 0.25 * ratio
                smoothed = NormalizedPoint(
                    x=prev.x + alpha * (raw.x - prev.x),
                    y=prev.y + alpha * (raw.y - prev.y),
                )
            else:
                smoothed = NormalizedPoint(x=raw.x, y=raw.y)
            self._smoothed[slot] = smoothed
            tracked.append(
                TrackedHand(
                    slot=slot,
                    landmarks=landmarks,
                    pointer=NormalizedPoint(x=smoothed.x, y=smoothed.y),
                )
            )

        if 0 not in used_slots:
            self._smoothed[0] = None
        if 1 not in used_slots:
            self._smoothed[1] = None

        tracked.sort(key=lambda h: h.slot)
        return tracked

    def _emit_detection_and_preview(
        self,
        landmarker: HandLandmarker,
        detect_bgr: np.ndarray,
        preview_bgr: np.ndarray,
        last_preview_ns: int,
    ) -> int:
        small_rgb = np.ascontiguousarray(cv2.cvtColor(detect_bgr, cv2.COLOR_BGR2RGB))
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=small_rgb)
        now_ms = time.monotonic_ns() // 1_000_000
        ts_ms = now_ms if now_ms > self._last_timestamp_ms else self._last_timestamp_ms + 1
        self._last_timestamp_ms = ts_ms
        result = landmarker.detect_for_video(mp_image, ts_ms)
        tracked = self._smooth_hands(result.hand_landmarks or [])
        self.hands_ready.emit(tracked)

        now_ns = time.monotonic_ns()
        if now_ns - last_preview_ns >= PREVIEW_INTERVAL_NS:
            with self._preview_lock:
                can_emit = not self._preview_pending
                if can_emit:
                    self._preview_pending = True
            if can_emit:
                last_preview_ns = now_ns
                preview_rgb = np.ascontiguousarray(cv2.cvtColor(preview_bgr, cv2.COLOR_BGR2RGB))
                h, w, ch = preview_rgb.shape
                qimg = QImage(preview_rgb.data, w, h, w * ch, QImage.Format.Format_RGB888).copy()
                self.preview_ready.emit(qimg)
        return last_preview_ns

    def _run_opencv(self, landmarker: HandLandmarker) -> None:
        self.status_changed.emit("Iniciando cámara...")
        camera_index = int(self._device.device_id) if isinstance(self._device.device_id, int) else 0
        cap = None
        try:
            cap = self._open_capture(camera_index)
            if not cap.isOpened():
                self.error_occurred.emit("No se pudo abrir la cámara web.")
                return
            self.status_changed.emit("Detección de 2 manos activa")
            last_preview_ns = 0
            while self._running:
                ok, frame = cap.read()
                if not ok:
                    time.sleep(0.005)
                    continue
                mirrored = cv2.flip(frame, 1)
                small = cv2.resize(mirrored, (DETECT_WIDTH, DETECT_HEIGHT), interpolation=cv2.INTER_LINEAR)
                last_preview_ns = self._emit_detection_and_preview(
                    landmarker, small, mirrored, last_preview_ns
                )
        finally:
            if cap is not None:
                try:
                    cap.release()
                except Exception:
                    pass

    def _run_realsense(self, landmarker: HandLandmarker) -> None:
        if rs is None:
            self.error_occurred.emit("pyrealsense2 no está instalado en este entorno.")
            return
        self.status_changed.emit("Iniciando Intel RealSense...")
        pipeline = rs.pipeline()
        serial = str(self._device.device_id).strip()
        started = False
        try:
            cfg = rs.config()
            if serial:
                cfg.enable_device(serial)
            cfg.enable_stream(rs.stream.color, CAPTURE_WIDTH, CAPTURE_HEIGHT, rs.format.bgr8, CAPTURE_FPS)
            cfg.enable_stream(rs.stream.depth, RS_DEPTH_WIDTH, RS_DEPTH_HEIGHT, rs.format.z16, CAPTURE_FPS)
            try:
                profile = pipeline.start(cfg)
            except RuntimeError:
                cfg = rs.config()
                if serial:
                    cfg.enable_device(serial)
                cfg.enable_stream(rs.stream.color, RS_DEPTH_WIDTH, RS_DEPTH_HEIGHT, rs.format.bgr8, CAPTURE_FPS)
                cfg.enable_stream(rs.stream.depth, RS_DEPTH_WIDTH, RS_DEPTH_HEIGHT, rs.format.z16, CAPTURE_FPS)
                profile = pipeline.start(cfg)
            started = True

            align = rs.align(rs.stream.color)
            depth_scale = float(profile.get_device().first_depth_sensor().get_depth_scale())
            self.status_changed.emit("Detección de 2 manos activa (RealSense)")
            last_preview_ns = 0

            while self._running:
                try:
                    frames = pipeline.wait_for_frames(timeout_ms=1000)
                except RuntimeError:
                    continue
                aligned = align.process(frames)
                color_frame = aligned.get_color_frame()
                depth_frame = aligned.get_depth_frame()
                if not color_frame or not depth_frame:
                    continue

                color_img = np.asanyarray(color_frame.get_data())
                mirrored_color = cv2.flip(color_img, 1)
                small_color = cv2.resize(mirrored_color, (DETECT_WIDTH, DETECT_HEIGHT), interpolation=cv2.INTER_LINEAR)

                filter_enabled, max_depth = self._get_depth_filter()
                if filter_enabled:
                    depth_img = np.asanyarray(depth_frame.get_data())
                    mirrored_depth = cv2.flip(depth_img, 1)
                    small_depth = cv2.resize(
                        mirrored_depth,
                        (DETECT_WIDTH, DETECT_HEIGHT),
                        interpolation=cv2.INTER_NEAREST,
                    )
                    depth_m = small_depth.astype(np.float32) * depth_scale
                    far_mask = depth_m > max_depth
                    small_color = small_color.copy()
                    small_color[far_mask] = 0

                last_preview_ns = self._emit_detection_and_preview(
                    landmarker, small_color, mirrored_color, last_preview_ns
                )
        finally:
            if started:
                try:
                    pipeline.stop()
                except Exception:
                    pass

    def run(self) -> None:
        self._running = True
        self._smoothed = [None, None]
        self._last_timestamp_ms = 0
        landmarker = None
        try:
            if not self._model_path.exists():
                self.error_occurred.emit(f"No se encontró el modelo local: {self._model_path}")
                return

            self.status_changed.emit("Cargando modelo MediaPipe local...")
            options = HandLandmarkerOptions(
                base_options=BaseOptions(model_asset_path=str(self._model_path)),
                running_mode=RunningMode.VIDEO,
                num_hands=2,
                min_hand_detection_confidence=0.5,
                min_hand_presence_confidence=0.5,
                min_tracking_confidence=0.5,
            )
            landmarker = HandLandmarker.create_from_options(options)

            if self._device.backend == "realsense":
                self._run_realsense(landmarker)
            else:
                self._run_opencv(landmarker)
        except Exception as exc:
            self.error_occurred.emit(str(exc) or "Error en el hilo de visión.")
        finally:
            self._running = False
            if landmarker is not None:
                try:
                    landmarker.close()
                except Exception:
                    pass
