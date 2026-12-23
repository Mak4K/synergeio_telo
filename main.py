"""Σημείο εκκίνησης της desktop εφαρμογής Διαχείρισης Συνεργείου Αυτοκινήτων.

Εκκίνηση με μία εντολή:
    python main.py
"""
from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from database import DB_PATH, ensure_directories
from init_db import init_database
from ui.styles import APP_QSS
from ui.windows import LoginWindow, MainWindow


class WorkshopApp:
    def __init__(self):
        self.qt_app = QApplication(sys.argv)
        self.qt_app.setApplicationName("M&M Auto Service — Διαχείριση Συνεργείου")
        self.qt_app.setStyle("Fusion")
        self.qt_app.setStyleSheet(APP_QSS)

        self.login_window: LoginWindow | None = None
        self.main_window: MainWindow | None = None

    def start(self) -> int:
        ensure_directories()
        # Αυτόματη δημιουργία & seed του demo.db αν δεν υπάρχει
        if not DB_PATH.exists():
            init_database(seed_if_empty=True)
        else:
            # Διασφάλιση ότι υπάρχουν οι πίνακες και demo users σε περίπτωση κενού αρχείου
            init_database(seed_if_empty=True)

        self.show_login()
        return self.qt_app.exec()

    def show_login(self) -> None:
        if self.main_window is not None:
            self.main_window.close()
            self.main_window = None
        self.login_window = LoginWindow(on_login_success=self.show_main)
        self.login_window.show()

    def show_main(self, user) -> None:
        if self.login_window is not None:
            self.login_window.close()
            self.login_window = None
        self.main_window = MainWindow(current_user=user, on_logout=self.show_login)
        self.main_window.show()


def main() -> int:
    app = WorkshopApp()
    return app.start()


if __name__ == "__main__":
    raise SystemExit(main())
