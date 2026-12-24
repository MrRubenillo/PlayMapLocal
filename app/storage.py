import json
import math
from pathlib import Path
import re
import time
import unicodedata
from typing import Any

from app.models import (
    GameSettings,
    OaxacaSettings,
    OaxacaSpeed,
    OptionCount,
    Question,
    QuestionBank,
    create_default_bank,
    generate_id,
)

from app.paths import data_dir

DATA_DIR = data_dir()
BANKS_PATH = DATA_DIR / "banks.json"
SETTINGS_PATH = DATA_DIR / "settings.json"
VALID_SPEEDS: tuple[OaxacaSpeed, ...] = ("slow", "normal", "fast")


def _ensure_data_dir() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)


def _normalize_text(value: str) -> str:
    decomposed = unicodedata.normalize("NFD", value.strip().lower())
    return "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")


def _sanitize_question(raw: Any) -> Question | None:
    if not isinstance(raw, dict):
        return None
    text = raw.get("text", "")
    if not isinstance(text, str):
        return None
    text = text.strip()
    raw_options = raw.get("options")
    if not isinstance(raw_options, list):
        return None
    cleaned = [item.strip() for item in raw_options if isinstance(item, str) and item.strip()]
    if not text or len(cleaned) < 2:
        return None
    raw_count = raw.get("optionCount", raw.get("option_count"))
    option_count: OptionCount = 2 if len(cleaned) == 2 or raw_count == 2 else 3
    options = cleaned[:option_count]
    if len(options) < 2:
        return None
    raw_index = raw.get("correctIndex", raw.get("correct_index", 0))
    if isinstance(raw_index, (int, float)) and not isinstance(raw_index, bool):
        idx = int(raw_index)
    else:
        idx = 0
    correct_index = idx if 0 <= idx < len(options) else 0
    raw_id = raw.get("id")
    qid = raw_id.strip() if isinstance(raw_id, str) and raw_id.strip() else generate_id("q")
    return Question(
        id=qid,
        text=text,
        options=options,
        correct_index=correct_index,
        option_count=2 if len(options) == 2 else 3,
    )


def _sanitize_bank(raw: Any) -> QuestionBank | None:
    if not isinstance(raw, dict):
        return None
    raw_name = raw.get("name")
    name = raw_name.strip() if isinstance(raw_name, str) and raw_name.strip() else "Banco sin nombre"
    raw_questions = raw.get("questions")
    questions: list[Question] = []
    if isinstance(raw_questions, list):
        for item in raw_questions:
            q = _sanitize_question(item)
            if q is not None:
                questions.append(q)
    raw_id = raw.get("id")
    bid = raw_id.strip() if isinstance(raw_id, str) and raw_id.strip() else generate_id("bank")
    raw_updated = raw.get("updatedAt", raw.get("updated_at"))
    updated_at = int(raw_updated) if isinstance(raw_updated, (int, float)) else int(time.time() * 1000)
    return QuestionBank(id=bid, name=name, questions=questions, updated_at=updated_at)


def _question_to_dict(q: Question) -> dict[str, Any]:
    return {
        "id": q.id,
        "text": q.text,
        "options": list(q.options),
        "correctIndex": q.correct_index,
        "optionCount": q.option_count,
    }


def _bank_to_dict(bank: QuestionBank) -> dict[str, Any]:
    return {
        "id": bank.id,
        "name": bank.name,
        "questions": [_question_to_dict(q) for q in bank.questions],
        "updatedAt": bank.updated_at,
    }


def save_banks_state(banks: list[QuestionBank], active_bank_id: str) -> None:
    _ensure_data_dir()
    payload = {
        "activeBankId": active_bank_id,
        "banks": [_bank_to_dict(b) for b in banks],
    }
    BANKS_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def load_banks_state() -> tuple[list[QuestionBank], str]:
    _ensure_data_dir()
    if not BANKS_PATH.exists():
        seed = [create_default_bank()]
        save_banks_state(seed, seed[0].id)
        return seed, seed[0].id
    try:
        parsed = json.loads(BANKS_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        seed = [create_default_bank()]
        save_banks_state(seed, seed[0].id)
        return seed, seed[0].id

    if isinstance(parsed, list):
        raw_banks = parsed
        stored_active = ""
    elif isinstance(parsed, dict):
        raw_banks = parsed.get("banks", [])
        raw_active = parsed.get("activeBankId", "")
        stored_active = raw_active if isinstance(raw_active, str) else ""
    else:
        raw_banks = []
        stored_active = ""

    banks: list[QuestionBank] = []
    if isinstance(raw_banks, list):
        for item in raw_banks:
            bank = _sanitize_bank(item)
            if bank is not None:
                banks.append(bank)

    if not banks:
        banks = [create_default_bank()]
        save_banks_state(banks, banks[0].id)
        return banks, banks[0].id

    active_id = stored_active if any(b.id == stored_active for b in banks) else banks[0].id
    return banks, active_id


def save_settings(quiz_settings: GameSettings, oaxaca_settings: OaxacaSettings) -> None:
    _ensure_data_dir()
    payload = {
        "quiz": {
            "questionTimeSec": quiz_settings.question_time_sec,
            "dwellTimeSec": quiz_settings.dwell_time_sec,
            "soundEnabled": quiz_settings.sound_enabled,
        },
        "oaxaca": {
            "durationSec": oaxaca_settings.duration_sec,
            "speed": oaxaca_settings.speed,
        },
    }
    SETTINGS_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def load_settings() -> tuple[GameSettings, OaxacaSettings]:
    _ensure_data_dir()
    default_quiz = GameSettings()
    default_oaxaca = OaxacaSettings()
    if not SETTINGS_PATH.exists():
        save_settings(default_quiz, default_oaxaca)
        return default_quiz, default_oaxaca
    try:
        parsed = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return default_quiz, default_oaxaca
    if not isinstance(parsed, dict):
        return default_quiz, default_oaxaca

    raw_quiz = parsed.get("quiz", parsed)
    if isinstance(raw_quiz, dict):
        qt = raw_quiz.get("questionTimeSec")
        question_time = int(round(qt)) if isinstance(qt, (int, float)) and 5 <= qt <= 120 else default_quiz.question_time_sec
        dt = raw_quiz.get("dwellTimeSec")
        dwell_time = round(float(dt), 1) if isinstance(dt, (int, float)) and 0.4 <= dt <= 5.0 else default_quiz.dwell_time_sec
        se = raw_quiz.get("soundEnabled")
        sound_enabled = se if isinstance(se, bool) else default_quiz.sound_enabled
        quiz_settings = GameSettings(
            question_time_sec=question_time,
            dwell_time_sec=dwell_time,
            sound_enabled=sound_enabled,
        )
    else:
        quiz_settings = default_quiz

    raw_oax = parsed.get("oaxaca", {})
    if isinstance(raw_oax, dict):
        dur = raw_oax.get("durationSec")
        duration_sec = int(round(dur)) if isinstance(dur, (int, float)) and 15 <= dur <= 180 else default_oaxaca.duration_sec
        spd = raw_oax.get("speed")
        speed: OaxacaSpeed = spd if spd in VALID_SPEEDS else default_oaxaca.speed
        oaxaca_settings = OaxacaSettings(duration_sec=duration_sec, speed=speed)
    else:
        oaxaca_settings = default_oaxaca

    return quiz_settings, oaxaca_settings


def _resolve_correct_index(raw_correct: Any, options: list[str]) -> int:
    if isinstance(raw_correct, bool):
        return 0 if raw_correct else 1
    if isinstance(raw_correct, (int, float)) and math.isfinite(raw_correct):
        idx = int(raw_correct)
        if 0 <= idx < len(options):
            return idx
        if 1 <= idx <= len(options):
            return idx - 1
    if isinstance(raw_correct, str):
        cleaned = _normalize_text(raw_correct)
        if cleaned in ("a", "0", "1", "opcion a"):
            return 0
        if cleaned in ("b", "2", "opcion b"):
            return min(1, len(options) - 1)
        if cleaned in ("c", "3", "opcion c") and len(options) >= 3:
            return 2
        if cleaned in ("si", "yes", "true", "verdadero"):
            for i, opt in enumerate(options):
                if _normalize_text(opt) == "si":
                    return i
            return 0
        if cleaned in ("no", "false", "falso"):
            for i, opt in enumerate(options):
                if _normalize_text(opt) == "no":
                    return i
            return min(1, len(options) - 1)
        for i, opt in enumerate(options):
            if _normalize_text(opt) == cleaned:
                return i
    return 0


def _build_question(text: str, raw_options: list[str], raw_correct: Any) -> Question | None:
    clean_text = text.strip()
    options = [o.strip() for o in raw_options if o.strip() and o.strip() != "-"]
    if not clean_text or len(options) < 2:
        return None
    option_count: OptionCount = 2 if len(options) == 2 else 3
    trimmed = options[:option_count]
    correct_index = _resolve_correct_index(raw_correct, trimmed)
    return Question(
        id=generate_id("q"),
        text=clean_text,
        options=trimmed,
        correct_index=correct_index,
        option_count=option_count,
    )


def _strip_code_fences(raw: str) -> str:
    trimmed = raw.strip()
    match = re.match(r"^```(?:json|markdown|md)?\s*([\s\S]*?)\s*```$", trimmed, re.IGNORECASE)
    return match.group(1).strip() if match else trimmed


def _parse_json_questions(raw: str) -> list[Question]:
    cleaned = _strip_code_fences(raw)
    parsed = json.loads(cleaned)
    items: list[Any] | None = None
    if isinstance(parsed, list):
        items = parsed
    elif isinstance(parsed, dict):
        if isinstance(parsed.get("questions"), list):
            items = parsed["questions"]
        elif isinstance(parsed.get("preguntas"), list):
            items = parsed["preguntas"]
    if items is None:
        return []
    results: list[Question] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        text = ""
        for key in ("text", "question", "pregunta"):
            val = item.get(key)
            if isinstance(val, str) and val.strip():
                text = val
                break
        options: list[str] = []
        candidate_array = item.get("options") if isinstance(item.get("options"), list) else item.get("opciones")
        if isinstance(candidate_array, list):
            options = [v for v in candidate_array if isinstance(v, str)]
        else:
            for keys in (("a", "A", "opcionA"), ("b", "B", "opcionB"), ("c", "C", "opcionC")):
                for key in keys:
                    val = item.get(key)
                    if isinstance(val, str):
                        options.append(val)
                        break
        raw_correct: Any = 0
        for key in ("correctIndex", "correct", "correcta", "respuesta", "answer"):
            if key in item and item[key] is not None:
                raw_correct = item[key]
                break
        q = _build_question(text, options, raw_correct)
        if q is not None:
            results.append(q)
    return results


def _split_markdown_row(line: str) -> list[str]:
    trimmed = line.strip().removeprefix("|").removesuffix("|")
    return [cell.strip() for cell in trimmed.split("|")]


def _is_separator_row(cells: list[str]) -> bool:
    return bool(cells) and all(re.match(r"^:?-{2,}:?$", cell) for cell in cells)


def _is_header_row(cells: list[str]) -> bool:
    first = _normalize_text(cells[0]) if cells else ""
    return first in ("pregunta", "question", "texto", "#")


def _parse_markdown_table(raw: str) -> list[Question]:
    lines = [line.strip() for line in raw.splitlines() if "|" in line]
    if len(lines) < 2:
        return []
    results: list[Question] = []
    for i, line in enumerate(lines):
        cells = _split_markdown_row(line)
        if len(cells) < 4:
            continue
        if _is_separator_row(cells):
            continue
        if i == 0 and _is_header_row(cells):
            continue
        if len(cells) == 4:
            text, opt_a, opt_b, correct = cells
            q = _build_question(text, [opt_a, opt_b], correct)
            if q is not None:
                results.append(q)
            continue
        offset = 1 if cells[0].isdigit() and len(cells) >= 6 else 0
        text = cells[offset]
        opt_a = cells[offset + 1]
        opt_b = cells[offset + 2]
        opt_c = cells[offset + 3]
        correct = cells[offset + 4] if offset + 4 < len(cells) else "A"
        opts = [opt_a, opt_b, opt_c] if opt_c and opt_c != "-" else [opt_a, opt_b]
        q = _build_question(text, opts, correct)
        if q is not None:
            results.append(q)
    return results


def parse_imported_questions(raw: str) -> list[Question]:
    trimmed = _strip_code_fences(raw)
    if not trimmed:
        raise ValueError("Pega un arreglo JSON o una tabla Markdown antes de importar.")
    if trimmed.startswith("[") or trimmed.startswith("{"):
        try:
            json_questions = _parse_json_questions(trimmed)
        except json.JSONDecodeError as exc:
            raise ValueError("El formato JSON es inválido. Verifica comillas, comas y corchetes.") from exc
        if not json_questions:
            raise ValueError("El JSON no contiene preguntas válidas con al menos 2 opciones.")
        return json_questions
    md_questions = _parse_markdown_table(trimmed)
    if not md_questions:
        raise ValueError(
            "No se pudieron detectar preguntas. Usa JSON o una tabla Markdown: | Pregunta | A | B | C | Correcta |"
        )
    return md_questions
