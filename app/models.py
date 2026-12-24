from dataclasses import dataclass, field
import time
from typing import Literal
import uuid

OptionCount = Literal[2, 3]
GameMode = Literal["quiz", "oaxaca"]
GamePhase = Literal["idle", "playing", "paused", "feedback", "finished"]
OaxacaSpeed = Literal["slow", "normal", "fast"]
OaxacaPhase = Literal["idle", "playing", "paused", "finished"]

DEFAULT_BANK_ID = "bank-mexico-cultura-general"
LETTERS = ("A", "B", "C")


@dataclass
class Question:
    id: str
    text: str
    options: list[str]
    correct_index: int
    option_count: OptionCount


@dataclass
class QuestionBank:
    id: str
    name: str
    questions: list[Question] = field(default_factory=list)
    updated_at: int = field(default_factory=lambda: int(time.time() * 1000))


@dataclass
class GameSettings:
    question_time_sec: int = 15
    dwell_time_sec: float = 1.5
    sound_enabled: bool = True


@dataclass
class OaxacaSettings:
    duration_sec: int = 60
    speed: OaxacaSpeed = "normal"


@dataclass
class FeedbackResult:
    selected_index: int | None
    correct_index: int
    is_correct: bool
    is_timeout: bool


@dataclass
class GameState:
    phase: GamePhase
    bank_name: str
    question_index: int
    total_questions: int
    current_question: Question | None
    score: int
    correct_count: int
    time_left_sec: float
    question_time_sec: int
    active_zone: int | None
    dwell_progress: float
    feedback: FeedbackResult | None


@dataclass
class NormalizedPoint:
    x: float
    y: float


@dataclass
class TrackedHand:
    slot: int
    landmarks: list[NormalizedPoint]
    pointer: NormalizedPoint


@dataclass(frozen=True)
class OaxacaCatalogEntry:
    sprite_id: str
    label: str
    is_good: bool


@dataclass
class OaxacaItem:
    id: int
    sprite_id: str
    label: str
    is_good: bool
    x: float
    y: float
    radius: float
    vy: float


@dataclass
class OaxacaFloatingText:
    id: int
    text: str
    x: float
    y: float
    is_good: bool
    age: float
    max_age: float


@dataclass
class OaxacaParticle:
    x: float
    y: float
    vx: float
    vy: float
    color: str
    radius: float
    age: float
    max_age: float


@dataclass
class OaxacaPointer:
    slot: int
    x: float
    y: float


@dataclass
class OaxacaState:
    phase: OaxacaPhase
    time_left_sec: float
    duration_sec: int
    speed: OaxacaSpeed
    score: int
    combo: int
    best_combo: int
    hits: int
    misses: int
    items: list[OaxacaItem] = field(default_factory=list)
    floating_texts: list[OaxacaFloatingText] = field(default_factory=list)
    particles: list[OaxacaParticle] = field(default_factory=list)
    pointers: list[OaxacaPointer] = field(default_factory=list)


OAXACA_GOOD_ITEMS: tuple[OaxacaCatalogEntry, ...] = (
    OaxacaCatalogEntry("aguacate", "Aguacate", True),
    OaxacaCatalogEntry("elote", "Elote", True),
    OaxacaCatalogEntry("calabaza", "Calabaza", True),
    OaxacaCatalogEntry("frijol", "Frijol", True),
    OaxacaCatalogEntry("nopal", "Nopal", True),
    OaxacaCatalogEntry("chile", "Chile", True),
    OaxacaCatalogEntry("cacao", "Cacao", True),
    OaxacaCatalogEntry("chapulin", "Chapulín", True),
    OaxacaCatalogEntry("mango", "Mango", True),
    OaxacaCatalogEntry("quelites", "Quelites", True),
)

OAXACA_BAD_ITEMS: tuple[OaxacaCatalogEntry, ...] = (
    OaxacaCatalogEntry("refresco", "Refresco", False),
    OaxacaCatalogEntry("frituras", "Frituras", False),
    OaxacaCatalogEntry("dona", "Dona", False),
    OaxacaCatalogEntry("dulces", "Dulces", False),
    OaxacaCatalogEntry("hamburguesa", "Hamburguesa", False),
    OaxacaCatalogEntry("galletas", "Galletas", False),
    OaxacaCatalogEntry("jugo", "Jugo azucarado", False),
)


def generate_id(prefix: str = "id") -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8]}"


def create_default_bank() -> QuestionBank:
    return QuestionBank(
        id=DEFAULT_BANK_ID,
        name="Cultura General y México",
        updated_at=int(time.time() * 1000),
        questions=[
            Question(
                id="q-default-1",
                text="¿En qué estado de México se encuentra la zona arqueológica de Chichén Itzá?",
                options=["Quintana Roo", "Yucatán", "Campeche"],
                correct_index=1,
                option_count=3,
            ),
            Question(
                id="q-default-2",
                text="¿En qué año inició el movimiento de Independencia de México?",
                options=["1810", "1821", "1910"],
                correct_index=0,
                option_count=3,
            ),
            Question(
                id="q-default-3",
                text="¿Cuál es la capital del estado de Nuevo León?",
                options=["Saltillo", "Guadalajara", "Monterrey"],
                correct_index=2,
                option_count=3,
            ),
            Question(
                id="q-default-4",
                text="¿El ajolote mexicano es un anfibio endémico de los canales de Xochimilco?",
                options=["Sí", "No"],
                correct_index=0,
                option_count=2,
            ),
            Question(
                id="q-default-5",
                text="¿Cuál es el planeta más grande del sistema solar?",
                options=["Saturno", "Júpiter", "Neptuno"],
                correct_index=1,
                option_count=3,
            ),
            Question(
                id="q-default-6",
                text="¿En qué alcaldía de la Ciudad de México se ubica la Casa Azul de Frida Kahlo?",
                options=["Coyoacán", "Tlalpan", "Xochimilco"],
                correct_index=0,
                option_count=3,
            ),
            Question(
                id="q-default-7",
                text='¿Qué escritora novohispana es conocida como "La Décima Musa"?',
                options=["Rosario Castellanos", "Elena Poniatowska", "Sor Juana Inés de la Cruz"],
                correct_index=2,
                option_count=3,
            ),
            Question(
                id="q-default-8",
                text="¿México tiene costa únicamente en el océano Pacífico?",
                options=["Sí", "No"],
                correct_index=1,
                option_count=2,
            ),
            Question(
                id="q-default-9",
                text="¿Cuál es el símbolo químico del oro en la tabla periódica?",
                options=["Ag", "Au", "Or"],
                correct_index=1,
                option_count=3,
            ),
            Question(
                id="q-default-10",
                text="¿Cómo se llama la pirámide más alta de Teotihuacán?",
                options=["Pirámide del Sol", "Pirámide de la Luna", "Templo de Kukulkán"],
                correct_index=0,
                option_count=3,
            ),
        ],
    )
