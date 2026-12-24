import sys

from PySide6.QtWidgets import QApplication

from app.control_window import ControlWindow
from app.sprites import preload_sprites
from app.theme import APP_STYLESHEET


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("PlayMap Local")
    app.setStyleSheet(APP_STYLESHEET)
    preload_sprites()
    window = ControlWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
