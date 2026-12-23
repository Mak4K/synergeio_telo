"""Βοηθητικά παράθυρα διαλόγου (Dialogs) για PySide6."""
from __future__ import annotations

from datetime import date
from pathlib import Path

from PySide6.QtCore import QDate, Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QComboBox,
    QDateEdit,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from models import PHOTO_CATEGORIES, RECEIPT_TYPES, SparePart, User, Vehicle
from services import ImportReport


def fmt_eur(value) -> str:
    if value is None:
        return "—"
    return f"{value:.2f} €".replace(".", ",")


def fmt_date(d: date | None) -> str:
    return d.strftime("%d/%m/%Y") if d else "—"


def open_file_in_os(path: Path) -> None:
    """Ανοίγει το δημιουργημένο PDF ή εικόνα με την προεπιλεγμένη εφαρμογή του συστήματος."""
    import os
    import sys
    import subprocess

    try:
        if sys.platform.startswith("win"):
            os.startfile(str(path))  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(path)])
        else:
            subprocess.Popen(["xdg-open", str(path)])
    except Exception:
        pass


class OpenWorkOrderDialog(QDialog):
    """Διάλογος ανοίγματος νέου εκκρεμούς δελτίου εργασίας (Π3.1, Π5.1, Π5.2)."""

    def __init__(self, vehicles: list[Vehicle], mechanics: list[User], parent=None, default_vehicle_id: int | None = None):
        super().__init__(parent)
        self.setWindowTitle("Άνοιγμα Νέου Δελτίου Εργασίας")
        self.setMinimumWidth(520)
        self._vehicles_by_id = {v.id: v for v in vehicles}

        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.vehicle_combo = QComboBox()
        for v in vehicles:
            last_km, _ = v.get_last_odometer()
            km_hint = f" (τελ. {last_km:,} km)".replace(",", ".") if last_km is not None else " (1η επίσκεψη)"
            self.vehicle_combo.addItem(f"{v.plate_number} — {v.brand} {v.model} ({v.customer.full_name}){km_hint}", v.id)
        if default_vehicle_id is not None:
            idx = self.vehicle_combo.findData(default_vehicle_id)
            if idx >= 0:
                self.vehicle_combo.setCurrentIndex(idx)
        self.vehicle_combo.currentIndexChanged.connect(self._update_last_km_hint)

        self.entry_date = QDateEdit(QDate.currentDate())
        self.entry_date.setCalendarPopup(True)
        self.entry_date.setDisplayFormat("dd/MM/yyyy")
        self.entry_date.setMaximumDate(QDate.currentDate())

        self.last_km_label = QLabel("—")
        self.last_km_label.setStyleSheet("color: #52606D; font-weight: 600;")

        self.odometer_spin = QSpinBox()
        self.odometer_spin.setRange(0, 9_999_999)
        self.odometer_spin.valueChanged.connect(self._check_decrease_hint)

        self.justification_edit = QLineEdit()
        self.justification_edit.setPlaceholderText("Υποχρεωτική (≥ 5 χαρ.) μόνο αν τα km είναι λιγότερα από την προηγούμενη ένδειξη")

        self.mechanic_combo = QComboBox()
        self.mechanic_combo.addItem("— Χωρίς ανάθεση —", None)
        for m in mechanics:
            self.mechanic_combo.addItem(f"{m.full_name} ({m.role_label})", m.id)

        self.complaint_edit = QPlainTextEdit()
        self.complaint_edit.setPlaceholderText("Περιγραφή βλάβης / αιτήματος πελάτη (5–1000 χαρακτήρες)...")
        self.complaint_edit.setFixedHeight(90)

        form.addRow("Όχημα:", self.vehicle_combo)
        form.addRow("Ημ/νία Εισόδου:", self.entry_date)
        form.addRow("Προηγούμενη ένδειξη:", self.last_km_label)
        form.addRow("Ένδειξη Χιλιομετρητή (km):", self.odometer_spin)
        form.addRow("Αιτιολόγηση μείωσης km:", self.justification_edit)
        form.addRow("Υπεύθυνος Μηχανικός:", self.mechanic_combo)
        form.addRow("Περιγραφή Βλάβης:", self.complaint_edit)
        layout.addLayout(form)

        self.warning_label = QLabel("")
        self.warning_label.setStyleSheet("color: #B45309; font-weight: 600;")
        self.warning_label.setWordWrap(True)
        layout.addWidget(self.warning_label)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Άνοιγμα Δελτίου")
        buttons.button(QDialogButtonBox.StandardButton.Ok).setProperty("class", "primaryBtn")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Ακύρωση")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self._update_last_km_hint()

    def _update_last_km_hint(self) -> None:
        vid = self.vehicle_combo.currentData()
        v = self._vehicles_by_id.get(vid)
        if v is None:
            self.last_km_label.setText("—")
            return
        last_km, last_dt = v.get_last_odometer()
        if last_km is None:
            self.last_km_label.setText("Καμία προηγούμενη καταγραφή")
        else:
            self.last_km_label.setText(f"{last_km:,} km ({fmt_date(last_dt)})".replace(",", "."))
            if self.odometer_spin.value() == 0:
                self.odometer_spin.setValue(last_km)
        self._check_decrease_hint()

    def _check_decrease_hint(self) -> None:
        vid = self.vehicle_combo.currentData()
        v = self._vehicles_by_id.get(vid)
        if v is None:
            return
        last_km, _ = v.get_last_odometer()
        if last_km is not None and self.odometer_spin.value() < last_km:
            self.warning_label.setText(
                f"⚠ Προσοχή: Η ένδειξη είναι μικρότερη από την προηγούμενη ({last_km:,} km). "
                "Απαιτείται αιτιολόγηση τουλάχιστον 5 χαρακτήρων."
            )
        else:
            self.warning_label.setText("")

    def values(self) -> dict:
        qd = self.entry_date.date()
        return {
            "vehicle_id": self.vehicle_combo.currentData(),
            "entry_date": date(qd.year(), qd.month(), qd.day()),
            "odometer_km": self.odometer_spin.value(),
            "odometer_justification": self.justification_edit.text().strip(),
            "mechanic_id": self.mechanic_combo.currentData(),
            "complaint": self.complaint_edit.toPlainText().strip(),
        }


class CloseWorkOrderDialog(QDialog):
    """Διάλογος κλεισίματος δελτίου εργασίας και έκδοσης παραστατικού (Π3.3, UC-8)."""

    def __init__(self, wo_id: int, min_date: date, summary_text: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Κλείσιμο Δελτίου Εργασίας #{wo_id}")
        self.setMinimumWidth(440)

        layout = QVBoxLayout(self)
        info = QLabel(summary_text)
        info.setStyleSheet(
            "background-color: #EFF6FF; border: 1px solid #BFDBFE; border-radius: 6px; padding: 10px; font-weight: 600;"
        )
        info.setWordWrap(True)
        layout.addWidget(info)

        form = QFormLayout()
        self.exit_date = QDateEdit(QDate.currentDate())
        self.exit_date.setCalendarPopup(True)
        self.exit_date.setDisplayFormat("dd/MM/yyyy")

        self.receipt_type = QComboBox()
        self.receipt_type.addItems(RECEIPT_TYPES)

        self.receipt_number = QLineEdit()
        self.receipt_number.setPlaceholderText("π.χ. ΑΠΥ-0002 ή ΤΙΜ-0010")
        self.receipt_number.setMaxLength(30)

        form.addRow("Ημ/νία Εξόδου:", self.exit_date)
        form.addRow("Τύπος Παραστατικού:", self.receipt_type)
        form.addRow("Αριθμός Παραστατικού:", self.receipt_number)
        layout.addLayout(form)

        warn = QLabel("⚠ Μετά το κλείσιμο, το δελτίο και οι τιμές του κλειδώνουν οριστικά.")
        warn.setStyleSheet("color: #92400E; font-size: 9pt;")
        layout.addWidget(warn)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Οριστικό Κλείσιμο")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Ακύρωση")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def values(self) -> dict:
        qd = self.exit_date.date()
        return {
            "exit_date": date(qd.year(), qd.month(), qd.day()),
            "receipt_type": self.receipt_type.currentText(),
            "receipt_number": self.receipt_number.text().strip(),
        }


class PhotoUploadDialog(QDialog):
    """Διάλογος επιλογής φωτογραφίας JPEG/PNG <= 5 MB (Π6.3)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Επισύναψη Φωτογραφίας (JPEG/PNG ≤ 5 MB)")
        self.setMinimumWidth(460)
        self.selected_path: str = ""

        layout = QVBoxLayout(self)
        form = QFormLayout()

        file_row = QHBoxLayout()
        self.path_edit = QLineEdit()
        self.path_edit.setReadOnly(True)
        self.path_edit.setPlaceholderText("Επιλέξτε αρχείο εικόνας...")
        browse_btn = QPushButton("Αναζήτηση...")
        browse_btn.clicked.connect(self._browse)
        file_row.addWidget(self.path_edit)
        file_row.addWidget(browse_btn)

        self.category_combo = QComboBox()
        self.category_combo.addItems(PHOTO_CATEGORIES)

        self.caption_edit = QLineEdit()
        self.caption_edit.setMaxLength(200)
        self.caption_edit.setPlaceholderText("Προαιρετική λεζάντα (έως 200 χαρακτήρες)")

        form.addRow("Αρχείο:", file_row)
        form.addRow("Κατηγορία:", self.category_combo)
        form.addRow("Λεζάντα:", self.caption_edit)
        layout.addLayout(form)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Αποθήκευση Φωτογραφίας")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Ακύρωση")
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _browse(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Επιλογή Φωτογραφίας",
            "",
            "Εικόνες (*.jpg *.jpeg *.png);;Όλα τα αρχεία (*.*)",
        )
        if path:
            self.selected_path = path
            self.path_edit.setText(path)

    def _on_accept(self) -> None:
        if not self.selected_path:
            QMessageBox.warning(self, "Ελλιπή στοιχεία", "Επιλέξτε ένα αρχείο εικόνας.")
            return
        self.accept()

    def values(self) -> dict:
        return {
            "source_path": self.selected_path,
            "category": self.category_combo.currentText(),
            "caption": self.caption_edit.text().strip(),
        }


class ImagePreviewDialog(QDialog):
    """Προβολή συνημμένης φωτογραφίας σε μεγέθυνση."""

    def __init__(self, image_path: Path, title: str, caption: str = "", parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(760, 560)
        layout = QVBoxLayout(self)

        lbl = QLabel()
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        pix = QPixmap(str(image_path))
        if not pix.isNull():
            lbl.setPixmap(pix.scaled(720, 480, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        else:
            lbl.setText("Αδυναμία φόρτωσης εικόνας.")
        layout.addWidget(lbl, 1)

        if caption:
            cap = QLabel(caption)
            cap.setAlignment(Qt.AlignmentFlag.AlignCenter)
            cap.setStyleSheet("color: #52606D; font-style: italic;")
            layout.addWidget(cap)

        close_btn = QPushButton("Κλείσιμο")
        close_btn.clicked.connect(self.accept)
        layout.addWidget(close_btn, alignment=Qt.AlignmentFlag.AlignRight)


class CsvImportReportDialog(QDialog):
    """Αναφορά αποτελεσμάτων εισαγωγής CSV ανταλλακτικών (Π7.2)."""

    def __init__(self, report: ImportReport, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Αναφορά Εισαγωγής CSV")
        self.setMinimumSize(620, 380)

        layout = QVBoxLayout(self)
        summary = QLabel(
            f"Σύνολο γραμμών: <b>{report.total_rows}</b> &nbsp;|&nbsp; "
            f"<span style='color:#059669'>Νέες εγγραφές: <b>{report.inserted}</b></span> &nbsp;|&nbsp; "
            f"<span style='color:#2563EB'>Ενημερωμένες: <b>{report.updated}</b></span> &nbsp;|&nbsp; "
            f"<span style='color:#DC2626'>Σφάλματα: <b>{len(report.rejected_rows)}</b></span>"
        )
        summary.setStyleSheet(
            "background-color: #FFFFFF; border: 1px solid #D9E2EC; border-radius: 6px; padding: 12px; font-size: 10.5pt;"
        )
        layout.addWidget(summary)

        if report.rejected_rows:
            layout.addWidget(QLabel("Απορριφθείσες γραμμές:"))
            tbl = QTableWidget(len(report.rejected_rows), 2)
            tbl.setHorizontalHeaderLabels(["Γραμμή CSV", "Αιτία Απόρριψης"])
            tbl.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
            tbl.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
            tbl.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
            for idx, (row_no, reason) in enumerate(report.rejected_rows):
                tbl.setItem(idx, 0, QTableWidgetItem(str(row_no)))
                tbl.setItem(idx, 1, QTableWidgetItem(reason))
            layout.addWidget(tbl, 1)
        else:
            ok_lbl = QLabel("✓ Όλες οι γραμμές εισήχθησαν/ενημερώθηκαν επιτυχώς χωρίς σφάλματα.")
            ok_lbl.setStyleSheet("color: #059669; font-weight: 600; padding: 10px;")
            layout.addWidget(ok_lbl)

        btn = QPushButton("OK")
        btn.clicked.connect(self.accept)
        layout.addWidget(btn, alignment=Qt.AlignmentFlag.AlignRight)


class QuickPartSelectDialog(QDialog):
    """Επιλογή ανταλλακτικού και ποσότητας για δελτίο ή πρότυπο."""

    def __init__(self, parts: list[SparePart], parent=None):
        super().__init__(parent)
        self.setWindowTitle("Προσθήκη Ανταλλακτικού")
        self.setMinimumWidth(460)
        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.part_combo = QComboBox()
        for p in parts:
            self.part_combo.addItem(f"{p.code} — {p.description} ({fmt_eur(p.unit_price)})", p.id)

        self.qty_spin = QSpinBox()
        self.qty_spin.setRange(1, 999)
        self.qty_spin.setValue(1)

        form.addRow("Ανταλλακτικό:", self.part_combo)
        form.addRow("Ποσότητα:", self.qty_spin)
        layout.addLayout(form)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Προσθήκη")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Ακύρωση")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def values(self) -> tuple[int | None, int]:
        return self.part_combo.currentData(), self.qty_spin.value()
