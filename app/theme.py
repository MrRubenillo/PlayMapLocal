APP_STYLESHEET = """
QMainWindow, QDialog, QWidget#rootWindow {
    background-color: #0d1424;
    color: #f1f5f9;
    font-family: "Inter", "Segoe UI", "Noto Sans", sans-serif;
    font-size: 13px;
}

QWidget {
    color: #f1f5f9;
}

QLabel {
    background: transparent;
    color: #f1f5f9;
}

QLabel[role="subtitle"] {
    color: #94a3b8;
    font-size: 11px;
}

QLabel[role="muted"] {
    color: #94a3b8;
    font-size: 12px;
}

QLabel[role="sectionTitle"] {
    color: #f1f5f9;
    font-size: 15px;
    font-weight: 700;
}

QLabel[role="cardTitle"] {
    color: #f1f5f9;
    font-size: 14px;
    font-weight: 700;
}

QLabel[role="brandBadge"] {
    background-color: #f5b82e;
    color: #0d1424;
    border-radius: 10px;
    font-size: 15px;
    font-weight: 800;
    padding: 0px;
}

QLabel[role="brandTitle"] {
    color: #f1f5f9;
    font-size: 16px;
    font-weight: 800;
}

QLabel[role="chip"] {
    background-color: rgba(255, 255, 255, 0.06);
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 11px;
    color: #f1f5f9;
    font-size: 11px;
    font-weight: 600;
    padding: 3px 10px;
}

QLabel[role="chipMuted"] {
    background-color: rgba(255, 255, 255, 0.04);
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 11px;
    color: #94a3b8;
    font-size: 11px;
    font-weight: 600;
    padding: 3px 10px;
}

QLabel[role="chipEmerald"] {
    background-color: rgba(16, 185, 129, 0.16);
    border: 1px solid rgba(16, 185, 129, 0.4);
    border-radius: 11px;
    color: #6ee7b7;
    font-size: 11px;
    font-weight: 700;
    padding: 3px 10px;
}

QLabel[role="chipAmber"] {
    background-color: rgba(245, 184, 46, 0.16);
    border: 1px solid rgba(245, 184, 46, 0.45);
    border-radius: 11px;
    color: #f5b82e;
    font-size: 11px;
    font-weight: 700;
    padding: 3px 10px;
}

QLabel[role="statusOnline"] {
    background-color: rgba(16, 185, 129, 0.16);
    border: 1px solid rgba(16, 185, 129, 0.45);
    border-radius: 13px;
    color: #6ee7b7;
    font-size: 12px;
    font-weight: 700;
    padding: 5px 10px;
}

QLabel[role="statusOffline"] {
    background-color: rgba(244, 63, 94, 0.12);
    border: 1px solid rgba(244, 63, 94, 0.35);
    border-radius: 13px;
    color: #fda4af;
    font-size: 12px;
    font-weight: 700;
    padding: 5px 10px;
}

QLabel[role="goodHeading"] {
    color: #6ee7b7;
    font-size: 12px;
    font-weight: 700;
}

QLabel[role="badHeading"] {
    color: #fda4af;
    font-size: 12px;
    font-weight: 700;
}

QLabel[role="errorBanner"] {
    background-color: rgba(244, 63, 94, 0.14);
    border: 1px solid rgba(244, 63, 94, 0.45);
    border-radius: 8px;
    color: #fecdd3;
    padding: 8px 12px;
    font-weight: 600;
}

QLabel[role="optionPill"] {
    background-color: #0f172a;
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 6px;
    color: #cbd5e1;
    padding: 3px 8px;
    font-size: 12px;
}

QLabel[role="optionPillCorrect"] {
    background-color: rgba(245, 184, 46, 0.16);
    border: 1px solid rgba(245, 184, 46, 0.55);
    border-radius: 6px;
    color: #f5b82e;
    padding: 3px 8px;
    font-size: 12px;
    font-weight: 700;
}

QFrame[role="topbar"] {
    background-color: #141d31;
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 14px;
}

QFrame[role="panel"] {
    background-color: #141d31;
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 14px;
}

QFrame[role="card"] {
    background-color: #0f172a;
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 12px;
}

QFrame[role="questionCard"] {
    background-color: #141d31;
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 12px;
}

QFrame[role="questionCardCurrent"] {
    background-color: #19243d;
    border: 1px solid #f5b82e;
    border-radius: 12px;
}

QFrame[role="modeSwitcher"] {
    background-color: #0d1424;
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 11px;
}

QFrame[role="catalogChipGood"] {
    background-color: rgba(16, 185, 129, 0.08);
    border: 1px solid rgba(16, 185, 129, 0.25);
    border-radius: 9px;
}

QFrame[role="catalogChipBad"] {
    background-color: rgba(244, 63, 94, 0.08);
    border: 1px solid rgba(244, 63, 94, 0.25);
    border-radius: 9px;
}

QPushButton {
    background-color: #1c2842;
    color: #f1f5f9;
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 9px;
    padding: 8px 14px;
    font-weight: 600;
}

QPushButton:hover {
    background-color: #243354;
    border-color: rgba(255, 255, 255, 0.16);
}

QPushButton:pressed {
    background-color: #172138;
}

QPushButton:disabled {
    background-color: #121a2d;
    color: #64748b;
    border-color: rgba(255, 255, 255, 0.05);
}

QPushButton[variant="accent"] {
    background-color: #f5b82e;
    color: #0d1424;
    border: 1px solid #f5b82e;
    font-weight: 800;
}

QPushButton[variant="accent"]:hover {
    background-color: #f8c652;
    border-color: #f8c652;
}

QPushButton[variant="accent"]:disabled {
    background-color: rgba(245, 184, 46, 0.28);
    color: rgba(13, 20, 36, 0.65);
    border-color: rgba(245, 184, 46, 0.28);
}

QPushButton[variant="secondary"] {
    background-color: #1c2842;
    color: #f1f5f9;
    border: 1px solid rgba(255, 255, 255, 0.08);
}

QPushButton[variant="secondary"]:hover {
    background-color: #243354;
}

QPushButton[variant="danger"] {
    background-color: rgba(244, 63, 94, 0.08);
    color: #fda4af;
    border: 1px solid rgba(244, 63, 94, 0.35);
}

QPushButton[variant="danger"]:hover {
    background-color: rgba(244, 63, 94, 0.18);
    border-color: rgba(244, 63, 94, 0.55);
}

QPushButton[variant="danger"]:disabled {
    background-color: transparent;
    color: #64748b;
    border-color: rgba(255, 255, 255, 0.06);
}

QPushButton[variant="toggleActive"] {
    background-color: rgba(245, 184, 46, 0.18);
    color: #f5b82e;
    border: 1px solid #f5b82e;
    font-weight: 700;
}

QPushButton[variant="modeBtn"] {
    background-color: transparent;
    color: #94a3b8;
    border: none;
    border-radius: 8px;
    padding: 6px 12px;
    font-weight: 700;
}

QPushButton[variant="modeBtn"]:hover {
    color: #f1f5f9;
    background-color: rgba(255, 255, 255, 0.04);
}

QPushButton[variant="modeBtn"]:checked {
    background-color: #f5b82e;
    color: #0d1424;
}

QPushButton[variant="correctPick"] {
    background-color: #0f172a;
    color: #94a3b8;
    border: 1px solid rgba(255, 255, 255, 0.12);
    border-radius: 8px;
    font-weight: 800;
    min-width: 38px;
    padding: 6px;
}

QPushButton[variant="correctPick"]:checked {
    background-color: #f5b82e;
    color: #0d1424;
    border-color: #f5b82e;
}

QPushButton[variant="mini"] {
    background-color: #1c2842;
    color: #f1f5f9;
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 7px;
    padding: 4px 10px;
    font-size: 12px;
    font-weight: 600;
}

QPushButton[variant="mini"]:hover {
    background-color: #243354;
}

QLineEdit, QTextEdit, QPlainTextEdit, QSpinBox, QDoubleSpinBox, QComboBox {
    background-color: #0f172a;
    color: #f1f5f9;
    border: 1px solid rgba(255, 255, 255, 0.1);
    border-radius: 8px;
    padding: 6px 10px;
    selection-background-color: #f5b82e;
    selection-color: #0d1424;
}

QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {
    border-color: #f5b82e;
}

QComboBox::drop-down {
    border: none;
    width: 24px;
}

QComboBox QAbstractItemView {
    background-color: #141d31;
    color: #f1f5f9;
    border: 1px solid rgba(255, 255, 255, 0.14);
    selection-background-color: #f5b82e;
    selection-color: #0d1424;
    outline: none;
}

QCheckBox {
    color: #cbd5e1;
    spacing: 8px;
}

QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border-radius: 4px;
    border: 1px solid rgba(255, 255, 255, 0.25);
    background-color: #0f172a;
}

QCheckBox::indicator:checked {
    background-color: #f5b82e;
    border-color: #f5b82e;
}

QScrollArea {
    background-color: transparent;
    border: none;
}

QScrollArea > QWidget > QWidget {
    background-color: transparent;
}

QWidget[role="scrollContent"] {
    background-color: transparent;
}

QScrollBar:vertical {
    background: transparent;
    width: 8px;
    margin: 2px;
}

QScrollBar::handle:vertical {
    background: rgba(255, 255, 255, 0.14);
    border-radius: 4px;
    min-height: 24px;
}

QScrollBar::handle:vertical:hover {
    background: rgba(245, 184, 46, 0.5);
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}

QScrollBar:horizontal {
    background: transparent;
    height: 8px;
    margin: 2px;
}

QScrollBar::handle:horizontal {
    background: rgba(255, 255, 255, 0.14);
    border-radius: 4px;
    min-width: 24px;
}

QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
    width: 0px;
}
"""
