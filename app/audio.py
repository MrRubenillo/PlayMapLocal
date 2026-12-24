import io
from pathlib import Path
import tempfile
import wave

import numpy as np
from PySide6.QtCore import QUrl
from PySide6.QtMultimedia import QSoundEffect

SAMPLE_RATE = 44100


def _oscillator(t: np.ndarray, freq: float, wave_type: str) -> np.ndarray:
    phase = 2.0 * np.pi * freq * t
    if wave_type == "square":
        return np.where(np.sin(phase) >= 0.0, 1.0, -1.0)
    if wave_type == "triangle":
        return (2.0 / np.pi) * np.arcsin(np.sin(phase))
    return np.sin(phase)


def _lowpass(samples: np.ndarray, cutoff_hz: float) -> np.ndarray:
    if cutoff_hz <= 0 or cutoff_hz >= SAMPLE_RATE * 0.45:
        return samples
    rc = 1.0 / (2.0 * np.pi * cutoff_hz)
    dt = 1.0 / SAMPLE_RATE
    alpha = dt / (rc + dt)
    out = np.empty_like(samples)
    acc = 0.0
    for i in range(samples.shape[0]):
        acc += alpha * (float(samples[i]) - acc)
        out[i] = acc
    return out


def _render_tone(
    freq: float,
    duration_sec: float,
    wave_type: str = "triangle",
    peak_gain: float = 0.8,
    cutoff_hz: float = 2800.0,
) -> np.ndarray:
    count = max(1, int(SAMPLE_RATE * duration_sec))
    t = np.arange(count, dtype=np.float64) / SAMPLE_RATE
    raw = _oscillator(t, freq, wave_type)
    filtered = _lowpass(raw, cutoff_hz)
    attack = max(1, int(SAMPLE_RATE * 0.014))
    env = np.empty(count, dtype=np.float64)
    if attack < count:
        env[:attack] = np.linspace(0.0, peak_gain, attack)
        decay_t = np.linspace(0.0, 1.0, count - attack)
        env[attack:] = peak_gain * np.power(0.0008, decay_t)
    else:
        env[:] = np.linspace(0.0, peak_gain, count)
    return filtered * env


def _mix_tones(specs: list[tuple[float, float, float, str, float, float]]) -> bytes:
    total_sec = max(delay + dur + 0.04 for _, dur, delay, _, _, _ in specs)
    mix = np.zeros(int(SAMPLE_RATE * total_sec), dtype=np.float64)
    for freq, dur, delay, wave_type, peak_gain, cutoff_hz in specs:
        tone = _render_tone(freq, dur, wave_type, peak_gain, cutoff_hz)
        start = int(delay * SAMPLE_RATE)
        end = min(mix.shape[0], start + tone.shape[0])
        mix[start:end] += tone[: end - start]
    compressed = np.tanh(mix * 1.45)
    peak = float(np.max(np.abs(compressed))) if compressed.size else 0.0
    if peak > 0.0:
        compressed = compressed * (0.95 / peak)
    pcm = np.clip(compressed * 32767.0, -32768.0, 32767.0).astype(np.int16)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(SAMPLE_RATE)
        wav_file.writeframes(pcm.tobytes())
    return buf.getvalue()


class SoundEngine:
    def __init__(self) -> None:
        self._enabled = True
        self._temp_dir: tempfile.TemporaryDirectory[str] | None = None
        self._effects: dict[str, QSoundEffect] = {}
        self._init_effects()

    def _init_effects(self) -> None:
        clips: dict[str, list[tuple[float, float, float, str, float, float]]] = {
            "tick_0": [(523.25, 0.09, 0.0, "triangle", 0.72, 3200.0)],
            "tick_1": [(659.25, 0.09, 0.0, "triangle", 0.72, 3200.0)],
            "tick_2": [(783.99, 0.09, 0.0, "triangle", 0.72, 3200.0)],
            "correct": [
                (523.25, 0.14, 0.0, "square", 0.76, 2400.0),
                (659.25, 0.14, 0.075, "square", 0.78, 2500.0),
                (783.99, 0.15, 0.15, "square", 0.82, 2600.0),
                (1046.5, 0.34, 0.225, "triangle", 0.88, 3600.0),
            ],
            "incorrect": [
                (329.63, 0.2, 0.0, "square", 0.8, 1400.0),
                (233.08, 0.32, 0.15, "square", 0.82, 1200.0),
            ],
            "timeout": [
                (440.0, 0.16, 0.0, "square", 0.8, 1800.0),
                (329.63, 0.3, 0.17, "square", 0.82, 1600.0),
            ],
            "finish": [
                (523.25, 0.15, 0.0, "square", 0.78, 2500.0),
                (659.25, 0.15, 0.09, "square", 0.8, 2600.0),
                (783.99, 0.16, 0.18, "square", 0.82, 2800.0),
                (1046.5, 0.38, 0.27, "triangle", 0.9, 3600.0),
                (1318.51, 0.45, 0.36, "triangle", 0.86, 3800.0),
            ],
        }
        try:
            self._temp_dir = tempfile.TemporaryDirectory(prefix="playmap_audio_")
            base = Path(self._temp_dir.name)
            for name, specs in clips.items():
                wav_path = base / f"{name}.wav"
                wav_path.write_bytes(_mix_tones(specs))
                effect = QSoundEffect()
                effect.setSource(QUrl.fromLocalFile(str(wav_path)))
                effect.setVolume(1.0)
                self._effects[name] = effect
        except Exception:
            self._effects.clear()

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = enabled

    def _play(self, name: str) -> None:
        if not self._enabled:
            return
        effect = self._effects.get(name)
        if effect is None:
            return
        try:
            if effect.isPlaying():
                effect.stop()
            effect.play()
        except Exception:
            return

    def play_tick(self, level: int = 0) -> None:
        clamped = max(0, min(2, level))
        self._play(f"tick_{clamped}")

    def play_correct(self) -> None:
        self._play("correct")

    def play_incorrect(self) -> None:
        self._play("incorrect")

    def play_timeout(self) -> None:
        self._play("timeout")

    def play_finish(self) -> None:
        self._play("finish")

    def cleanup(self) -> None:
        for effect in self._effects.values():
            try:
                effect.stop()
            except Exception:
                pass
        self._effects.clear()
        if self._temp_dir is not None:
            try:
                self._temp_dir.cleanup()
            except Exception:
                pass
            self._temp_dir = None
