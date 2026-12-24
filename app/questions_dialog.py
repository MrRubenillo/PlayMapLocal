import time

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from app.models import (
    LETTERS,
    OptionCount,
    Question,
    QuestionBank,
    create_default_bank,
    generate_id,
)
from app.storage import parse_imported_questions


class QuestionEditorDialog(QDialog):
    def __init__(self, question: Question | None = None, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Editar pregunta" if question else "Nueva pregunta")
        self.setMinimumWidth(520)
        self._option_count: OptionCount = question.option_count if question else 3
        self._correct_index: int = question.correct_index if question else 0
        self.result_question: Question | None = None
        self._editing_id = question.id if question else None

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 20, 20, 20)
        root.setSpacing(14)

        lbl_text = QLabel("Texto de la pregunta")
        lbl_text.setProperty("role", "cardTitle")
        self._text_edit = QTextEdit()
        self._text_edit.setPlaceholderText("Escribe aquí la pregunta...")
        self._text_edit.setFixedHeight(96)
        if question:
            self._text_edit.setPlainText(question.text)
        root.addWidget(lbl_text)
        root.addWidget(self._text_edit)

        mode_label = QLabel("Cantidad de opciones")
        mode_label.setProperty("role", "cardTitle")
        root.addWidget(mode_label)

        mode_row = QHBoxLayout()
        mode_row.setSpacing(8)
        self._btn_2 = QPushButton("2 opciones (Sí / No)")
        self._btn_2.setCheckable(True)
        self._btn_2.setProperty("variant", "modeBtn")
        self._btn_3 = QPushButton("3 opciones (A / B / C)")
        self._btn_3.setCheckable(True)
        self._btn_3.setProperty("variant", "modeBtn")
        self._btn_2.clicked.connect(lambda: self._set_option_count(2))
        self._btn_3.clicked.connect(lambda: self._set_option_count(3))
        mode_frame = QFrame()
        mode_frame.setProperty("role", "modeSwitcher")
        mf_layout = QHBoxLayout(mode_frame)
        mf_layout.setContentsMargins(4, 4, 4, 4)
        mf_layout.addWidget(self._btn_2)
        mf_layout.addWidget(self._btn_3)
        mode_row.addWidget(mode_frame)
        mode_row.addStretch(1)
        root.addLayout(mode_row)

        self._opt_inputs: list[QLineEdit] = []
        self._pick_btns: list[QPushButton] = []
        self._row_widgets: list[QWidget] = []

        for idx, letter in enumerate(LETTERS):
            row_w = QWidget()
            row_l = QHBoxLayout(row_w)
            row_l.setContentsMargins(0, 0, 0, 0)
            row_l.setSpacing(8)
            pick = QPushButton(letter)
            pick.setCheckable(True)
            pick.setProperty("variant", "correctPick")
            pick.clicked.connect(lambda _checked=False, i=idx: self._set_correct(i))
            edit = QLineEdit()
            edit.setPlaceholderText(f"Opción {letter}")
            if question and idx < len(question.options):
                edit.setText(question.options[idx])
            row_l.addWidget(pick)
            row_l.addWidget(edit, 1)
            root.addWidget(row_w)
            self._opt_inputs.append(edit)
            self._pick_btns.append(pick)
            self._row_widgets.append(row_w)

        hint = QLabel("Haz clic en la letra (A, B o C) para marcar la respuesta correcta.")
        hint.setProperty("role", "muted")
        root.addWidget(hint)

        self._error = QLabel("")
        self._error.setProperty("role", "errorBanner")
        self._error.hide()
        root.addWidget(self._error)

        btn_row = QHBoxLayout()
        btn_row.addStretch(1)
        cancel_btn = QPushButton("Cancelar")
        cancel_btn.setProperty("variant", "secondary")
        cancel_btn.clicked.connect(self.reject)
        save_btn = QPushButton("Guardar pregunta")
        save_btn.setProperty("variant", "accent")
        save_btn.clicked.connect(self._save)
        btn_row.addWidget(cancel_btn)
        btn_row.addWidget(save_btn)
        root.addLayout(btn_row)

        self._sync_mode()

    def _set_option_count(self, count: OptionCount) -> None:
        self._option_count = count
        if count == 2:
            if not self._opt_inputs[0].text().strip():
                self._opt_inputs[0].setText("Sí")
            if not self._opt_inputs[1].text().strip():
                self._opt_inputs[1].setText("No")
            if self._correct_index > 1:
                self._correct_index = 0
        self._sync_mode()

    def _set_correct(self, idx: int) -> None:
        if idx < self._option_count:
            self._correct_index = idx
            self._sync_mode()

    def _sync_mode(self) -> None:
        self._btn_2.setChecked(self._option_count == 2)
        self._btn_3.setChecked(self._option_count == 3)
        self._row_widgets[2].setVisible(self._option_count == 3)
        for idx, btn in enumerate(self._pick_btns):
            btn.setChecked(idx == self._correct_index)

    def _save(self) -> None:
        text = self._text_edit.toPlainText().strip()
        opts = [self._opt_inputs[i].text().strip() for i in range(self._option_count)]
        if not text or any(not o for o in opts):
            self._error.setText("Completa el texto de la pregunta y todas las opciones visibles.")
            self._error.show()
            return
        self.result_question = Question(
            id=self._editing_id or generate_id("q"),
            text=text,
            options=opts,
            correct_index=min(self._correct_index, len(opts) - 1),
            option_count=self._option_count,
        )
        self.accept()


class ImportQuestionsDialog(QDialog):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Importar preguntas (JSON o Tabla Markdown)")
        self.setMinimumSize(640, 460)
        self.imported_questions: list[Question] = []
        self.replace_existing = False

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 20, 20, 20)
        root.setSpacing(12)

        hint = QLabel("Pega un arreglo JSON o una tabla Markdown generada por cualquier herramienta.")
        hint.setProperty("role", "muted")
        root.addWidget(hint)

        self._textarea = QTextEdit()
        self._textarea.setPlaceholderText(
            'Ejemplo JSON:\n'
            '[\n'
            '  { "pregunta": "¿Capital de Jalisco?", "opciones": ["Guadalajara", "Zapopan", "Tequila"], "correcta": "A" },\n'
            '  { "pregunta": "¿El sol es una estrella?", "opciones": ["Sí", "No"], "correcta": "Sí" }\n'
            ']\n\n'
            'Ejemplo Tabla Markdown:\n'
            '| Pregunta | A | B | C | Correcta |\n'
            '| --- | --- | --- | --- | --- |\n'
            '| ¿Cuál es el río más largo de México? | Bravo | Lerma | Usumacinta | A |'
        )
        root.addWidget(self._textarea, 1)

        self._replace_check = QCheckBox(
            "Reemplazar todas las preguntas del banco actual (si no se marca, se agregan al final)"
        )
        root.addWidget(self._replace_check)

        self._error = QLabel("")
        self._error.setProperty("role", "errorBanner")
        self._error.setWordWrap(True)
        self._error.hide()
        root.addWidget(self._error)

        btn_row = QHBoxLayout()
        btn_row.addStretch(1)
        cancel_btn = QPushButton("Cancelar")
        cancel_btn.setProperty("variant", "secondary")
        cancel_btn.clicked.connect(self.reject)
        confirm_btn = QPushButton("Importar preguntas")
        confirm_btn.setProperty("variant", "accent")
        confirm_btn.clicked.connect(self._do_import)
        btn_row.addWidget(cancel_btn)
        btn_row.addWidget(confirm_btn)
        root.addLayout(btn_row)

    def _do_import(self) -> None:
        self._error.hide()
        try:
            self.imported_questions = parse_imported_questions(self._textarea.toPlainText())
            self.replace_existing = self._replace_check.isChecked()
            self.accept()
        except ValueError as exc:
            self._error.setText(str(exc))
            self._error.show()


class QuestionsDialog(QDialog):
    banks_changed = Signal()

    def __init__(
        self,
        banks: list[QuestionBank],
        active_bank_id: str,
        current_question_index: int = -1,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Bancos y Preguntas")
        self.resize(780, 640)
        self._banks = banks
        self._active_bank_id = active_bank_id
        self._current_question_index = current_question_index

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 20, 20, 20)
        root.setSpacing(14)

        header = QHBoxLayout()
        title_box = QVBoxLayout()
        title_lbl = QLabel("Bancos y Preguntas")
        title_lbl.setProperty("role", "sectionTitle")
        self._count_lbl = QLabel("")
        self._count_lbl.setProperty("role", "muted")
        title_box.addWidget(title_lbl)
        title_box.addWidget(self._count_lbl)
        header.addLayout(title_box)
        header.addStretch(1)
        close_btn = QPushButton("Cerrar")
        close_btn.setProperty("variant", "secondary")
        close_btn.clicked.connect(self.accept)
        header.addWidget(close_btn)
        root.addLayout(header)

        bank_card = QFrame()
        bank_card.setProperty("role", "panel")
        bc_layout = QVBoxLayout(bank_card)
        bc_layout.setContentsMargins(14, 14, 14, 14)
        bc_layout.setSpacing(10)

        self._bank_combo = QComboBox()
        self._bank_combo.currentIndexChanged.connect(self._on_bank_selected)
        bc_layout.addWidget(self._bank_combo)

        bank_btns = QHBoxLayout()
        bank_btns.setSpacing(8)
        btn_new_bank = QPushButton("+ Nuevo banco")
        btn_new_bank.setProperty("variant", "mini")
        btn_new_bank.clicked.connect(self._new_bank)
        btn_rename_bank = QPushButton("Renombrar")
        btn_rename_bank.setProperty("variant", "mini")
        btn_rename_bank.clicked.connect(self._rename_bank)
        self._btn_delete_bank = QPushButton("Eliminar")
        self._btn_delete_bank.setProperty("variant", "danger")
        self._btn_delete_bank.clicked.connect(self._delete_bank)
        btn_restore = QPushButton("Restaurar ejemplo")
        btn_restore.setProperty("variant", "mini")
        btn_restore.clicked.connect(self._restore_default)
        bank_btns.addWidget(btn_new_bank)
        bank_btns.addWidget(btn_rename_bank)
        bank_btns.addWidget(self._btn_delete_bank)
        bank_btns.addWidget(btn_restore)
        bank_btns.addStretch(1)
        bc_layout.addLayout(bank_btns)

        q_btns = QHBoxLayout()
        q_btns.setSpacing(8)
        btn_new_q = QPushButton("+ Nueva pregunta")
        btn_new_q.setProperty("variant", "accent")
        btn_new_q.clicked.connect(self._new_question)
        btn_import = QPushButton("Importar JSON / Markdown")
        btn_import.setProperty("variant", "secondary")
        btn_import.clicked.connect(self._import_questions)
        q_btns.addWidget(btn_new_q)
        q_btns.addWidget(btn_import)
        q_btns.addStretch(1)
        bc_layout.addLayout(q_btns)

        root.addWidget(bank_card)

        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.viewport().setAutoFillBackground(False)
        self._scroll.viewport().setStyleSheet("background-color: transparent;")
        self._list_container = QWidget()
        self._list_container.setProperty("role", "scrollContent")
        self._list_container.setAutoFillBackground(False)
        self._list_layout = QVBoxLayout(self._list_container)
        self._list_layout.setContentsMargins(0, 0, 6, 0)
        self._list_layout.setSpacing(10)
        self._scroll.setWidget(self._list_container)
        root.addWidget(self._scroll, 1)

        self._refresh_all()

    @property
    def active_bank_id(self) -> str:
        return self._active_bank_id

    def _get_active_bank(self) -> QuestionBank:
        for bank in self._banks:
            if bank.id == self._active_bank_id:
                return bank
        self._active_bank_id = self._banks[0].id
        return self._banks[0]

    def _refresh_all(self) -> None:
        self._bank_combo.blockSignals(True)
        self._bank_combo.clear()
        selected_idx = 0
        for idx, bank in enumerate(self._banks):
            self._bank_combo.addItem(f"{bank.name} ({len(bank.questions)})", bank.id)
            if bank.id == self._active_bank_id:
                selected_idx = idx
        self._bank_combo.setCurrentIndex(selected_idx)
        self._bank_combo.blockSignals(False)
        self._btn_delete_bank.setEnabled(len(self._banks) > 1)
        self._refresh_questions()

    def _refresh_questions(self) -> None:
        bank = self._get_active_bank()
        count = len(bank.questions)
        label = "pregunta" if count == 1 else "preguntas"
        self._count_lbl.setText(f"{bank.name}  ·  {count} {label}")

        while self._list_layout.count():
            item = self._list_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

        if count == 0:
            empty = QLabel("Este banco no tiene preguntas todavía. Crea una nueva o importa JSON / Markdown.")
            empty.setProperty("role", "muted")
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty.setWordWrap(True)
            empty.setContentsMargins(24, 48, 24, 48)
            self._list_layout.addWidget(empty)
            self._list_layout.addStretch(1)
            return

        for idx, q in enumerate(bank.questions):
            card = QFrame()
            is_curr = idx == self._current_question_index
            card.setProperty("role", "questionCardCurrent" if is_curr else "questionCard")
            cl = QVBoxLayout(card)
            cl.setContentsMargins(14, 12, 14, 12)
            cl.setSpacing(8)

            top = QHBoxLayout()
            num = QLabel(f"#{idx + 1}")
            num.setProperty("role", "chipAmber" if is_curr else "chip")
            opt_chip = QLabel("Sí / No" if q.option_count == 2 else "3 opciones")
            opt_chip.setProperty("role", "chipMuted")
            btn_edit = QPushButton("Editar")
            btn_edit.setProperty("variant", "mini")
            btn_edit.clicked.connect(lambda _c=False, qid=q.id: self._edit_question(qid))
            btn_del = QPushButton("Borrar")
            btn_del.setProperty("variant", "danger")
            btn_del.clicked.connect(lambda _c=False, qid=q.id: self._delete_question(qid))
            top.addWidget(num)
            top.addWidget(opt_chip)
            top.addStretch(1)
            top.addWidget(btn_edit)
            top.addWidget(btn_del)
            cl.addLayout(top)

            q_text = QLabel(q.text)
            q_text.setWordWrap(True)
            q_text.setStyleSheet("font-size: 13px; font-weight: 600; color: #f1f5f9;")
            cl.addWidget(q_text)

            opts_row = QHBoxLayout()
            opts_row.setSpacing(8)
            for opt_idx, opt in enumerate(q.options):
                pill = QLabel(f"{LETTERS[opt_idx]}: {opt}")
                pill.setProperty("role", "optionPillCorrect" if opt_idx == q.correct_index else "optionPill")
                pill.setWordWrap(True)
                opts_row.addWidget(pill)
            opts_row.addStretch(1)
            cl.addLayout(opts_row)

            self._list_layout.addWidget(card)

        self._list_layout.addStretch(1)

    def _emit_change(self) -> None:
        self._refresh_all()
        self.banks_changed.emit()

    def _on_bank_selected(self, index: int) -> None:
        bank_id = self._bank_combo.itemData(index)
        if isinstance(bank_id, str) and bank_id != self._active_bank_id:
            self._active_bank_id = bank_id
            self._current_question_index = -1
            self._emit_change()

    def _new_bank(self) -> None:
        name, ok = QInputDialog.getText(
            self,
            "Nuevo banco",
            "Nombre del nuevo banco de preguntas:",
            text=f"Banco {len(self._banks) + 1}",
        )
        if not ok or not name.strip():
            return
        created = QuestionBank(id=generate_id("bank"), name=name.strip(), questions=[], updated_at=int(time.time() * 1000))
        self._banks.append(created)
        self._active_bank_id = created.id
        self._current_question_index = -1
        self._emit_change()

    def _rename_bank(self) -> None:
        bank = self._get_active_bank()
        name, ok = QInputDialog.getText(self, "Renombrar banco", "Nuevo nombre del banco:", text=bank.name)
        if not ok or not name.strip():
            return
        bank.name = name.strip()
        bank.updated_at = int(time.time() * 1000)
        self._emit_change()

    def _delete_bank(self) -> None:
        if len(self._banks) <= 1:
            return
        bank = self._get_active_bank()
        reply = QMessageBox.question(self, "Eliminar banco", f'¿Eliminar el banco "{bank.name}"?')
        if reply != QMessageBox.StandardButton.Yes:
            return
        self._banks[:] = [b for b in self._banks if b.id != bank.id]
        self._active_bank_id = self._banks[0].id
        self._current_question_index = -1
        self._emit_change()

    def _restore_default(self) -> None:
        default_bank = create_default_bank()
        for idx, b in enumerate(self._banks):
            if b.id == default_bank.id:
                self._banks[idx] = default_bank
                break
        else:
            self._banks.insert(0, default_bank)
        self._active_bank_id = default_bank.id
        self._current_question_index = -1
        self._emit_change()

    def _new_question(self) -> None:
        dlg = QuestionEditorDialog(parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.result_question is not None:
            bank = self._get_active_bank()
            bank.questions.append(dlg.result_question)
            bank.updated_at = int(time.time() * 1000)
            self._emit_change()

    def _edit_question(self, qid: str) -> None:
        bank = self._get_active_bank()
        for idx, q in enumerate(bank.questions):
            if q.id == qid:
                dlg = QuestionEditorDialog(question=q, parent=self)
                if dlg.exec() == QDialog.DialogCode.Accepted and dlg.result_question is not None:
                    bank.questions[idx] = dlg.result_question
                    bank.updated_at = int(time.time() * 1000)
                    self._emit_change()
                return

    def _delete_question(self, qid: str) -> None:
        bank = self._get_active_bank()
        bank.questions = [q for q in bank.questions if q.id != qid]
        bank.updated_at = int(time.time() * 1000)
        self._emit_change()

    def _import_questions(self) -> None:
        dlg = ImportQuestionsDialog(parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.imported_questions:
            bank = self._get_active_bank()
            if dlg.replace_existing:
                bank.questions = list(dlg.imported_questions)
                self._current_question_index = -1
            else:
                bank.questions.extend(dlg.imported_questions)
            bank.updated_at = int(time.time() * 1000)
            self._emit_change()
