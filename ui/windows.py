"""Γραφική διεπαφή χρήστη PySide6 — Οθόνες ΟΘ-01 έως ΟΘ-09."""
from __future__ import annotations

import shutil
from datetime import date
from decimal import Decimal
from pathlib import Path

from PySide6.QtCore import QDate, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDateEdit,
    QDialog,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QSplitter,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from database import BASE_DIR, DB_PATH
from models import (
    FUEL_TYPES,
    NoteStatus,
    ROLE_LABELS,
    Role,
    User,
    WorkOrder,
    WorkOrderStatus,
)
from services import (
    add_note,
    add_or_update_part,
    anonymize_customer,
    apply_template,
    attach_photo,
    authenticate,
    close_work_order,
    create_customer,
    create_part,
    create_template,
    create_user,
    create_vehicle,
    delete_note,
    delete_part,
    delete_photo,
    delete_template,
    finalize_note,
    generate_customer_pdf,
    generate_search_results_pdf,
    generate_vehicle_pdf,
    generate_work_order_pdf,
    get_customer,
    get_odometer_history,
    get_settings,
    get_template,
    get_vehicle,
    get_work_order,
    import_spare_parts_csv,
    list_customers,
    list_mechanics,
    list_notes,
    list_parts,
    list_templates,
    list_users,
    list_vehicles,
    list_work_orders,
    open_work_order,
    remove_part,
    search_records,
    send_work_order_email_mock,
    update_customer,
    update_note,
    update_part,
    update_settings,
    update_template,
    update_user,
    update_vehicle,
    update_work_order_technical,
)
from .dialogs import (
    CloseWorkOrderDialog,
    CsvImportReportDialog,
    ImagePreviewDialog,
    OpenWorkOrderDialog,
    PhotoUploadDialog,
    QuickPartSelectDialog,
    fmt_date,
    fmt_eur,
    open_file_in_os,
)


def _page_header(title: str, subtitle: str) -> QVBoxLayout:
    box = QVBoxLayout()
    box.setSpacing(2)
    t = QLabel(title)
    t.setProperty("class", "pageTitle")
    s = QLabel(subtitle)
    s.setProperty("class", "pageSubtitle")
    box.addWidget(t)
    box.addWidget(s)
    return box


def _make_readonly_table(headers: list[str]) -> QTableWidget:
    tbl = QTableWidget(0, len(headers))
    tbl.setHorizontalHeaderLabels(headers)
    tbl.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    tbl.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
    tbl.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
    tbl.setAlternatingRowColors(True)
    tbl.verticalHeader().setVisible(False)
    tbl.horizontalHeader().setStretchLastSection(True)
    return tbl


# ==============================================================================
# ΟΘ-01: ΣΥΝΔΕΣΗ ΧΡΗΣΤΗ
# ==============================================================================
class LoginWindow(QWidget):
    """ΟΘ-01: Επαλήθευση στοιχείων σύνδεσης με bcrypt hashing (Π10.1, UC-1)."""

    def __init__(self, on_login_success):
        super().__init__()
        self.on_login_success = on_login_success
        self.setWindowTitle("Σύνδεση — Διαχείριση Συνεργείου Αυτοκινήτων")
        self.resize(460, 510)
        self.setStyleSheet("QWidget { background-color: #EFF3F8; }")

        root = QVBoxLayout(self)
        root.setAlignment(Qt.AlignmentFlag.AlignCenter)

        card = QFrame()
        card.setProperty("class", "card")
        card.setStyleSheet(
            "QFrame { background-color: #FFFFFF; border: 1px solid #D9E2EC; border-radius: 12px; }"
        )
        card.setFixedWidth(400)
        cl = QVBoxLayout(card)
        cl.setContentsMargins(28, 28, 28, 24)
        cl.setSpacing(12)

        badge = QLabel("🔧 M&M Auto Service")
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        badge.setStyleSheet("font-size: 16pt; font-weight: 800; color: #1B3352; border: none;")
        sub = QLabel("Σύστημα Διαχείρισης Συνεργείου Αυτοκινήτων\n(DEMO — SQLite Τοπική Βάση)")
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sub.setStyleSheet("font-size: 9pt; color: #52606D; border: none;")
        cl.addWidget(badge)
        cl.addWidget(sub)

        cl.addSpacing(8)
        u_lbl = QLabel("Όνομα Χρήστη (Username)")
        u_lbl.setStyleSheet("font-weight: 600; border: none;")
        self.username_edit = QLineEdit()
        self.username_edit.setPlaceholderText("π.χ. owner_admin")
        self.username_edit.setStyleSheet("background:#FFF; border:1px solid #CBD2D9; border-radius:5px; padding:6px;")

        p_lbl = QLabel("Κωδικός Πρόσβασης")
        p_lbl.setStyleSheet("font-weight: 600; border: none;")
        self.password_edit = QLineEdit()
        self.password_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.password_edit.setPlaceholderText("••••••••")
        self.password_edit.setStyleSheet("background:#FFF; border:1px solid #CBD2D9; border-radius:5px; padding:6px;")

        self.show_pwd = QCheckBox("Εμφάνιση κωδικού")
        self.show_pwd.setStyleSheet("border: none; color: #52606D; font-size: 9pt;")
        self.show_pwd.toggled.connect(
            lambda checked: self.password_edit.setEchoMode(
                QLineEdit.EchoMode.Normal if checked else QLineEdit.EchoMode.Password
            )
        )

        self.error_label = QLabel("")
        self.error_label.setStyleSheet("color: #DC2626; font-weight: 600; border: none;")
        self.error_label.setWordWrap(True)

        login_btn = QPushButton("Είσοδος στο Σύστημα")
        login_btn.setProperty("class", "primaryBtn")
        login_btn.setMinimumHeight(38)
        login_btn.clicked.connect(self._do_login)

        self.username_edit.returnPressed.connect(self._do_login)
        self.password_edit.returnPressed.connect(self._do_login)

        cl.addWidget(u_lbl)
        cl.addWidget(self.username_edit)
        cl.addWidget(p_lbl)
        cl.addWidget(self.password_edit)
        cl.addWidget(self.show_pwd)
        cl.addWidget(self.error_label)
        cl.addWidget(login_btn)

        # Γρήγορη επιλογή λογαριασμών DEMO
        demo_box = QFrame()
        demo_box.setStyleSheet("QFrame { background:#F8FAFC; border:1px solid #E2E8F0; border-radius:8px; }")
        dl = QVBoxLayout(demo_box)
        dl.setContentsMargins(10, 8, 10, 8)
        dl.setSpacing(6)
        dt = QLabel("Γρήγορη συμπλήρωση λογαριασμών δοκιμής:")
        dt.setStyleSheet("font-size: 8.5pt; color:#52606D; border:none; font-weight:600;")
        dl.addWidget(dt)
        btn_row = QHBoxLayout()
        for label, u, p in [
            ("Ιδιοκτήτης", "owner_admin", "OwnerPass123!"),
            ("Υποδοχή", "reception01", "RecepPass123!"),
            ("Μηχανικός", "mechanic01", "MechPass123!"),
        ]:
            b = QPushButton(label)
            b.setStyleSheet("font-size: 8.5pt; padding: 4px 6px;")
            b.clicked.connect(lambda _=False, uu=u, pp=p: self._fill_demo(uu, pp))
            btn_row.addWidget(b)
        dl.addLayout(btn_row)
        cl.addWidget(demo_box)

        root.addWidget(card)

    def _fill_demo(self, username: str, password: str) -> None:
        self.username_edit.setText(username)
        self.password_edit.setText(password)
        self.error_label.setText("")

    def _do_login(self) -> None:
        try:
            user = authenticate(self.username_edit.text(), self.password_edit.text())
        except Exception as exc:
            self.error_label.setText(str(exc))
            return
        self.error_label.setText("")
        self.password_edit.clear()
        self.on_login_success(user)


# ==============================================================================
# ΟΘ-02: ΚΕΝΤΡΙΚΟ ΜΕΝΟΥ / ΕΠΙΣΚΟΠΗΣΗ
# ==============================================================================
class DashboardPage(QWidget):
    def __init__(self, current_user: User, navigate_cb):
        super().__init__()
        self.current_user = current_user
        self.navigate_cb = navigate_cb

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(14)

        layout.addLayout(_page_header(
            "ΟΘ-02 Κεντρικό Μενού",
            f"Καλώς ήρθατε, {current_user.full_name} ({current_user.role_label}) — {fmt_date(date.today())}",
        ))

        # Stat cards
        stats_row = QHBoxLayout()
        stats_row.setSpacing(12)
        self.card_today = self._build_stat_card("Εκκρεμή Σήμερα", "0", "#D97706")
        self.card_pending = self._build_stat_card("Σύνολο Εκκρεμών", "0", "#2563EB")
        self.card_closed = self._build_stat_card("Κλειστά Δελτία", "0", "#059669")
        self.card_vehicles = self._build_stat_card("Οχήματα", "0", "#4F46E5")
        stats_row.addWidget(self.card_today)
        stats_row.addWidget(self.card_pending)
        stats_row.addWidget(self.card_closed)
        stats_row.addWidget(self.card_vehicles)
        layout.addLayout(stats_row)

        # Pending Work Orders Table
        grp = QGroupBox("Εκκρεμή Δελτία Εργασίας")
        gl = QVBoxLayout(grp)

        top = QHBoxLayout()
        self.today_only_cb = QCheckBox("Εμφάνιση μόνο σημερινών δελτίων")
        self.today_only_cb.setChecked(True)
        self.today_only_cb.toggled.connect(self.refresh)
        top.addWidget(self.today_only_cb)
        top.addStretch()

        if current_user.role in (Role.OWNER.value, Role.RECEPTION.value):
            new_wo_btn = QPushButton("+ Νέο Δελτίο Εργασίας")
            new_wo_btn.setProperty("class", "primaryBtn")
            new_wo_btn.clicked.connect(lambda: self.navigate_cb("workorders", {"action": "new"}))
            top.addWidget(new_wo_btn)

        refresh_btn = QPushButton("Ανανέωση")
        refresh_btn.clicked.connect(self.refresh)
        top.addWidget(refresh_btn)
        gl.addLayout(top)

        self.table = _make_readonly_table([
            "Αρ.", "Πινακίδα", "Πελάτης", "Μάρκα / Μοντέλο", "Είσοδος", "Χιλιόμετρα", "Μηχανικός", "Βλάβη",
        ])
        self.table.doubleClicked.connect(self._open_selected_wo)
        gl.addWidget(self.table, 1)
        hint = QLabel("Διπλό κλικ σε δελτίο για άμεσο άνοιγμα στην οθόνη ΟΘ-05.")
        hint.setStyleSheet("color: #616E7C; font-size: 8.5pt;")
        gl.addWidget(hint)
        layout.addWidget(grp, 1)

        self.refresh()

    def _build_stat_card(self, label: str, val: str, accent: str) -> QFrame:
        f = QFrame()
        f.setProperty("class", "statCard")
        f.setStyleSheet(
            f"QFrame {{ background:#FFFFFF; border:1px solid #D9E2EC; border-left: 5px solid {accent}; border-radius:8px; padding:10px; }}"
        )
        fl = QVBoxLayout(f)
        v_lbl = QLabel(val)
        v_lbl.setProperty("class", "statValue")
        v_lbl.setObjectName("val")
        l_lbl = QLabel(label)
        l_lbl.setProperty("class", "statLabel")
        fl.addWidget(v_lbl)
        fl.addWidget(l_lbl)
        return f

    def refresh(self) -> None:
        all_pending = list_work_orders(status=WorkOrderStatus.PENDING.value)
        today_pending = [w for w in all_pending if w.entry_date == date.today()]
        closed = list_work_orders(status=WorkOrderStatus.CLOSED.value)
        vehicles = list_vehicles()

        self.card_today.findChild(QLabel, "val").setText(str(len(today_pending)))
        self.card_pending.findChild(QLabel, "val").setText(str(len(all_pending)))
        self.card_closed.findChild(QLabel, "val").setText(str(len(closed)))
        self.card_vehicles.findChild(QLabel, "val").setText(str(len(vehicles)))

        rows = today_pending if self.today_only_cb.isChecked() else all_pending
        self.table.setRowCount(len(rows))
        for i, wo in enumerate(rows):
            id_item = QTableWidgetItem(f"#{wo.id}")
            id_item.setData(Qt.ItemDataRole.UserRole, wo.id)
            self.table.setItem(i, 0, id_item)
            self.table.setItem(i, 1, QTableWidgetItem(wo.vehicle.plate_number))
            self.table.setItem(i, 2, QTableWidgetItem(wo.vehicle.customer.full_name))
            self.table.setItem(i, 3, QTableWidgetItem(f"{wo.vehicle.brand} {wo.vehicle.model}"))
            self.table.setItem(i, 4, QTableWidgetItem(fmt_date(wo.entry_date)))
            self.table.setItem(i, 5, QTableWidgetItem(f"{wo.odometer_km:,} km".replace(",", ".")))
            self.table.setItem(i, 6, QTableWidgetItem(wo.mechanic.full_name if wo.mechanic else "—"))
            self.table.setItem(i, 7, QTableWidgetItem(wo.complaint[:70]))
        self.table.resizeColumnsToContents()
        self.table.horizontalHeader().setStretchLastSection(True)

    def _open_selected_wo(self) -> None:
        row = self.table.currentRow()
        if row < 0:
            return
        wo_id = self.table.item(row, 0).data(Qt.ItemDataRole.UserRole)
        self.navigate_cb("workorders", {"work_order_id": wo_id})


# ==============================================================================
# ΟΘ-03: ΔΙΑΧΕΙΡΙΣΗ ΠΕΛΑΤΩΝ
# ==============================================================================
class CustomersPage(QWidget):
    def __init__(self, current_user: User, navigate_cb):
        super().__init__()
        self.current_user = current_user
        self.navigate_cb = navigate_cb
        self.selected_id: int | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(10)
        layout.addLayout(_page_header(
            "ΟΘ-03 Διαχείριση Πελατών",
            "Δημιουργία, τροποποίηση, αναζήτηση καρτελών πελατών και προβολή των οχημάτων τους (Π1.1–Π1.3).",
        ))

        search_row = QHBoxLayout()
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Αναζήτηση με ονοματεπώνυμο, ΑΦΜ, τηλέφωνο ή e-mail...")
        self.search_edit.textChanged.connect(self.refresh)
        search_row.addWidget(self.search_edit)
        new_btn = QPushButton("+ Νέος Πελάτης")
        new_btn.clicked.connect(self._clear_form)
        search_row.addWidget(new_btn)
        layout.addLayout(search_row)

        splitter = QSplitter(Qt.Orientation.Horizontal)

        # Αριστερά: Λίστα πελατών
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        self.table = _make_readonly_table(["ID", "Ονοματεπώνυμο / Επωνυμία", "ΑΦΜ", "Τηλέφωνο", "E-mail", "Οχήματα"])
        self.table.itemSelectionChanged.connect(self._on_select)
        ll.addWidget(self.table)
        splitter.addWidget(left)

        # Δεξιά: Φόρμα & Οχήματα πελάτη
        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(8, 0, 0, 0)

        form_grp = QGroupBox("Στοιχεία Πελάτη")
        form = QFormLayout(form_grp)
        self.name_edit = QLineEdit()
        self.afm_edit = QLineEdit()
        self.afm_edit.setMaxLength(9)
        self.afm_edit.setPlaceholderText("9 ψηφία")
        self.phone_edit = QLineEdit()
        self.phone_edit.setPlaceholderText("10–15 ψηφία")
        self.email_edit = QLineEdit()
        self.email_edit.setPlaceholderText("προαιρετικό")
        self.addr_edit = QLineEdit()
        form.addRow("Ονομ/μο / Επωνυμία:*", self.name_edit)
        form.addRow("ΑΦΜ (9 ψηφία):*", self.afm_edit)
        form.addRow("Τηλέφωνο:*", self.phone_edit)
        form.addRow("E-mail:", self.email_edit)
        form.addRow("Διεύθυνση:*", self.addr_edit)

        btns = QHBoxLayout()
        self.save_btn = QPushButton("Αποθήκευση")
        self.save_btn.setProperty("class", "primaryBtn")
        self.save_btn.clicked.connect(self._save)
        self.pdf_btn = QPushButton("Εκτύπωση PDF")
        self.pdf_btn.clicked.connect(self._export_pdf)
        self.gdpr_btn = QPushButton("Ανωνυμοποίηση (GDPR)")
        self.gdpr_btn.setProperty("class", "warningBtn")
        self.gdpr_btn.clicked.connect(self._anonymize)
        self.gdpr_btn.setVisible(current_user.role == Role.OWNER.value)
        btns.addWidget(self.save_btn)
        btns.addWidget(self.pdf_btn)
        btns.addWidget(self.gdpr_btn)
        form.addRow(btns)
        rl.addWidget(form_grp)

        v_grp = QGroupBox("Οχήματα Πελάτη")
        vl = QVBoxLayout(v_grp)
        self.vehicles_table = _make_readonly_table(["Πινακίδα", "Μάρκα / Μοντέλο", "Καύσιμο", "Κυβισμός"])
        self.vehicles_table.doubleClicked.connect(self._open_vehicle)
        vl.addWidget(self.vehicles_table)
        add_v_btn = QPushButton("+ Νέο Όχημα για τον Πελάτη")
        add_v_btn.clicked.connect(self._add_vehicle_for_customer)
        vl.addWidget(add_v_btn, alignment=Qt.AlignmentFlag.AlignLeft)
        rl.addWidget(v_grp, 1)

        splitter.addWidget(right)
        splitter.setSizes([520, 460])
        layout.addWidget(splitter, 1)
        self.refresh()

    def refresh(self) -> None:
        customers = list_customers(self.search_edit.text())
        self.table.setRowCount(len(customers))
        for i, c in enumerate(customers):
            id_item = QTableWidgetItem(str(c.id))
            id_item.setData(Qt.ItemDataRole.UserRole, c.id)
            self.table.setItem(i, 0, id_item)
            self.table.setItem(i, 1, QTableWidgetItem(c.full_name))
            self.table.setItem(i, 2, QTableWidgetItem(c.afm))
            self.table.setItem(i, 3, QTableWidgetItem(c.phone))
            self.table.setItem(i, 4, QTableWidgetItem(c.email or "—"))
            self.table.setItem(i, 5, QTableWidgetItem(str(len(c.vehicles))))
        self.table.resizeColumnsToContents()
        self.table.horizontalHeader().setStretchLastSection(True)

    def _on_select(self) -> None:
        row = self.table.currentRow()
        if row < 0:
            return
        cid = self.table.item(row, 0).data(Qt.ItemDataRole.UserRole)
        c = get_customer(cid)
        if not c:
            return
        self.selected_id = c.id
        self.name_edit.setText(c.full_name)
        self.afm_edit.setText(c.afm)
        self.phone_edit.setText(c.phone)
        self.email_edit.setText(c.email)
        self.addr_edit.setText(c.address)

        self.vehicles_table.setRowCount(len(c.vehicles))
        for i, v in enumerate(c.vehicles):
            it = QTableWidgetItem(v.plate_number)
            it.setData(Qt.ItemDataRole.UserRole, v.id)
            self.vehicles_table.setItem(i, 0, it)
            self.vehicles_table.setItem(i, 1, QTableWidgetItem(f"{v.brand} {v.model}"))
            self.vehicles_table.setItem(i, 2, QTableWidgetItem(v.fuel_type))
            self.vehicles_table.setItem(i, 3, QTableWidgetItem(f"{v.engine_cc} cm³"))
        self.vehicles_table.resizeColumnsToContents()

    def _clear_form(self) -> None:
        self.selected_id = None
        self.table.clearSelection()
        self.name_edit.clear()
        self.afm_edit.clear()
        self.phone_edit.clear()
        self.email_edit.clear()
        self.addr_edit.clear()
        self.vehicles_table.setRowCount(0)
        self.name_edit.setFocus()

    def _save(self) -> None:
        try:
            if self.selected_id is None:
                c = create_customer(
                    self.current_user,
                    self.name_edit.text(),
                    self.afm_edit.text(),
                    self.phone_edit.text(),
                    self.email_edit.text(),
                    self.addr_edit.text(),
                )
                msg = f"Ο πελάτης «{c.full_name}» δημιουργήθηκε (ID: {c.id})."
                self.selected_id = c.id
            else:
                c = update_customer(
                    self.current_user,
                    self.selected_id,
                    self.name_edit.text(),
                    self.afm_edit.text(),
                    self.phone_edit.text(),
                    self.email_edit.text(),
                    self.addr_edit.text(),
                )
                msg = f"Τα στοιχεία του πελάτη «{c.full_name}» ενημερώθηκαν."
            QMessageBox.information(self, "Επιτυχία", msg)
            self.refresh()
        except Exception as exc:
            QMessageBox.warning(self, "Σφάλμα Επικύρωσης", str(exc))

    def _export_pdf(self) -> None:
        if self.selected_id is None:
            QMessageBox.information(self, "Επιλογή", "Επιλέξτε πρώτα έναν πελάτη.")
            return
        try:
            pdf = generate_customer_pdf(self.selected_id)
            open_file_in_os(pdf)
            QMessageBox.information(self, "PDF", f"Η καρτέλα πελάτη αποθηκεύτηκε στο:\n{pdf}")
        except Exception as exc:
            QMessageBox.warning(self, "Σφάλμα PDF", str(exc))

    def _anonymize(self) -> None:
        if self.selected_id is None:
            return
        ans = QMessageBox.question(
            self,
            "Επιβεβαίωση GDPR",
            "Είστε βέβαιοι ότι θέλετε να ανωνυμοποιήσετε τα προσωπικά δεδομένα του πελάτη;\nΗ ενέργεια δεν αναιρείται.",
        )
        if ans != QMessageBox.StandardButton.Yes:
            return
        try:
            anonymize_customer(self.current_user, self.selected_id)
            self.refresh()
            self._on_select()
            QMessageBox.information(self, "GDPR", "Τα στοιχεία πελάτη ανωνυμοποιήθηκαν.")
        except Exception as exc:
            QMessageBox.warning(self, "Σφάλμα", str(exc))

    def _open_vehicle(self) -> None:
        row = self.vehicles_table.currentRow()
        if row < 0:
            return
        vid = self.vehicles_table.item(row, 0).data(Qt.ItemDataRole.UserRole)
        self.navigate_cb("vehicles", {"vehicle_id": vid})

    def _add_vehicle_for_customer(self) -> None:
        self.navigate_cb("vehicles", {"action": "new", "customer_id": self.selected_id})


# ==============================================================================
# ΟΘ-04: ΚΑΡΤΕΛΑ ΟΧΗΜΑΤΟΣ (ΤΕΧΝΙΚΑ, ΣΗΜΕΙΩΣΕΙΣ, ΧΙΛΙΟΜΕΤΡΑ & ΙΣΤΟΡΙΚΟ)
# ==============================================================================
class VehiclesPage(QWidget):
    def __init__(self, current_user: User, navigate_cb):
        super().__init__()
        self.current_user = current_user
        self.navigate_cb = navigate_cb
        self.can_edit_vehicle = current_user.role in (Role.OWNER.value, Role.RECEPTION.value)
        self.selected_vehicle_id: int | None = None
        self.selected_note_id: int | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(10)
        layout.addLayout(_page_header(
            "ΟΘ-04 Καρτέλες Οχήματος",
            "Τεχνικά στοιχεία, σημειώσεις (Προσωρινή/Οριστική), μεταβολή χιλιομέτρων (Δkm) και ιστορικό επισκέψεων (Π2, Π4, Π5.1).",
        ))

        top = QHBoxLayout()
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Αναζήτηση με πινακίδα, VIN, μάρκα, μοντέλο ή πελάτη...")
        self.search_edit.textChanged.connect(self.refresh)
        top.addWidget(self.search_edit)

        self.new_v_btn = QPushButton("+ Νέο Όχημα")
        self.new_v_btn.setEnabled(self.can_edit_vehicle)
        self.new_v_btn.clicked.connect(lambda: self._clear_vehicle_form(None))
        top.addWidget(self.new_v_btn)
        layout.addLayout(top)

        splitter = QSplitter(Qt.Orientation.Horizontal)

        self.table = _make_readonly_table(["Πινακίδα", "Μάρκα / Μοντέλο", "Κάτοχος", "Τελ. km"])
        self.table.itemSelectionChanged.connect(self._on_select_vehicle)
        splitter.addWidget(self.table)

        self.tabs = QTabWidget()

        # Tab 1: Τεχνικά στοιχεία
        tab_tech = QWidget()
        tl = QVBoxLayout(tab_tech)
        form = QFormLayout()
        self.cust_combo = QComboBox()
        self.plate_edit = QLineEdit()
        self.plate_edit.setMaxLength(12)
        self.vin_edit = QLineEdit()
        self.vin_edit.setMaxLength(17)
        self.vin_edit.setPlaceholderText("17 χαρακτήρες")
        self.brand_edit = QLineEdit()
        self.model_edit = QLineEdit()
        self.reg_date_edit = QDateEdit(QDate.currentDate())
        self.reg_date_edit.setCalendarPopup(True)
        self.reg_date_edit.setDisplayFormat("dd/MM/yyyy")
        self.reg_date_edit.setMaximumDate(QDate.currentDate())
        self.fuel_combo = QComboBox()
        self.fuel_combo.addItems(FUEL_TYPES)
        self.cc_spin = QSpinBox()
        self.cc_spin.setRange(0, 10000)
        self.cc_spin.setSuffix(" cm³")
        self.cc_spin.setValue(1600)

        for w in [
            self.cust_combo, self.plate_edit, self.vin_edit, self.brand_edit,
            self.model_edit, self.reg_date_edit, self.fuel_combo, self.cc_spin,
        ]:
            w.setEnabled(self.can_edit_vehicle)

        form.addRow("Κάτοχος (Πελάτης):*", self.cust_combo)
        form.addRow("Αρ. Κυκλοφορίας:*", self.plate_edit)
        form.addRow("Αρ. Πλαισίου (VIN):*", self.vin_edit)
        form.addRow("Μάρκα:*", self.brand_edit)
        form.addRow("Μοντέλο:*", self.model_edit)
        form.addRow("1η Άδεια Κυκλοφορίας:*", self.reg_date_edit)
        form.addRow("Τύπος Καυσίμου:*", self.fuel_combo)
        form.addRow("Κυβισμός:*", self.cc_spin)
        tl.addLayout(form)

        b_row = QHBoxLayout()
        self.save_v_btn = QPushButton("Αποθήκευση Οχήματος")
        self.save_v_btn.setProperty("class", "primaryBtn")
        self.save_v_btn.setEnabled(self.can_edit_vehicle)
        self.save_v_btn.clicked.connect(self._save_vehicle)
        self.pdf_v_btn = QPushButton("Εκτύπωση Καρτέλας (PDF)")
        self.pdf_v_btn.clicked.connect(self._export_pdf)
        self.open_wo_btn = QPushButton("+ Νέο Δελτίο για Όχημα")
        self.open_wo_btn.setEnabled(self.can_edit_vehicle)
        self.open_wo_btn.clicked.connect(self._open_new_wo_for_vehicle)
        b_row.addWidget(self.save_v_btn)
        b_row.addWidget(self.pdf_v_btn)
        b_row.addWidget(self.open_wo_btn)
        tl.addLayout(b_row)
        tl.addStretch()
        self.tabs.addTab(tab_tech, "Τεχνικά Στοιχεία")

        # Tab 2: Σημειώσεις (Προσωρινή vs Οριστική)
        tab_notes = QWidget()
        nl = QVBoxLayout(tab_notes)
        self.notes_table = _make_readonly_table(["ID", "Κατάσταση", "Ημερομηνία", "Συντάκτης", "Κείμενο"])
        self.notes_table.itemSelectionChanged.connect(self._on_select_note)
        nl.addWidget(self.notes_table, 1)

        self.note_text = QPlainTextEdit()
        self.note_text.setPlaceholderText("Γράψτε νέα προσωρινή σημείωση ή επιλέξτε μια προσωρινή για επεξεργασία...")
        self.note_text.setFixedHeight(75)
        nl.addWidget(self.note_text)

        n_btns = QHBoxLayout()
        self.note_add_btn = QPushButton("+ Προσθήκη (Προσωρινή)")
        self.note_add_btn.setProperty("class", "primaryBtn")
        self.note_add_btn.clicked.connect(self._add_note)
        self.note_edit_btn = QPushButton("Αποθήκευση Αλλαγής")
        self.note_edit_btn.clicked.connect(self._update_note)
        self.note_del_btn = QPushButton("Διαγραφή")
        self.note_del_btn.setProperty("class", "dangerBtn")
        self.note_del_btn.clicked.connect(self._delete_note)
        self.note_final_btn = QPushButton("🔒 Οριστικοποίηση")
        self.note_final_btn.setProperty("class", "warningBtn")
        self.note_final_btn.clicked.connect(self._finalize_note)
        n_btns.addWidget(self.note_add_btn)
        n_btns.addWidget(self.note_edit_btn)
        n_btns.addWidget(self.note_del_btn)
        n_btns.addWidget(self.note_final_btn)
        nl.addLayout(n_btns)
        self._update_note_buttons(None)
        self.tabs.addTab(tab_notes, "Σημειώσεις")

        # Tab 3: Χιλιόμετρα & Ιστορικό
        tab_hist = QWidget()
        hl = QVBoxLayout(tab_hist)
        hl.addWidget(QLabel("Ιστορικό Χιλιομέτρων & Χρονική Μεταβολή (Δkm, km/μήνα):"))
        self.odo_table = _make_readonly_table(["Δελτίο", "Ημερομηνία", "Χιλιόμετρα", "Δkm", "km/μήνα", "Αιτιολόγηση"])
        hl.addWidget(self.odo_table, 1)

        hl.addWidget(QLabel("Ιστορικό Επισκέψεων (διπλό κλικ για άνοιγμα δελτίου):"))
        self.hist_table = _make_readonly_table(["Δελτίο", "Είσοδος", "Έξοδος", "Μηχανικός", "Βλάβη", "Σύνολο", "Κατάσταση"])
        self.hist_table.doubleClicked.connect(self._open_history_wo)
        hl.addWidget(self.hist_table, 1)
        self.tabs.addTab(tab_hist, "Χιλιόμετρα & Ιστορικό")

        splitter.addWidget(self.tabs)
        splitter.setSizes([360, 620])
        layout.addWidget(splitter, 1)
        self.refresh()

    def _reload_customers_combo(self) -> None:
        current = self.cust_combo.currentData()
        self.cust_combo.clear()
        for c in list_customers():
            self.cust_combo.addItem(f"{c.full_name} ({c.afm})", c.id)
        if current is not None:
            idx = self.cust_combo.findData(current)
            if idx >= 0:
                self.cust_combo.setCurrentIndex(idx)

    def refresh(self) -> None:
        self._reload_customers_combo()
        vehicles = list_vehicles(self.search_edit.text())
        self.table.setRowCount(len(vehicles))
        for i, v in enumerate(vehicles):
            it = QTableWidgetItem(v.plate_number)
            it.setData(Qt.ItemDataRole.UserRole, v.id)
            self.table.setItem(i, 0, it)
            self.table.setItem(i, 1, QTableWidgetItem(f"{v.brand} {v.model}"))
            self.table.setItem(i, 2, QTableWidgetItem(v.customer.full_name))
            last_km, _ = v.get_last_odometer()
            self.table.setItem(i, 3, QTableWidgetItem(f"{last_km:,} km".replace(",", ".") if last_km is not None else "—"))
        self.table.resizeColumnsToContents()
        self.table.horizontalHeader().setStretchLastSection(True)

    def select_vehicle_by_id(self, vehicle_id: int) -> None:
        self.refresh()
        for i in range(self.table.rowCount()):
            if self.table.item(i, 0).data(Qt.ItemDataRole.UserRole) == vehicle_id:
                self.table.selectRow(i)
                return

    def start_new_vehicle(self, customer_id: int | None = None) -> None:
        self._reload_customers_combo()
        self._clear_vehicle_form(customer_id)
        self.tabs.setCurrentIndex(0)

    def _clear_vehicle_form(self, customer_id: int | None) -> None:
        self.selected_vehicle_id = None
        self.table.clearSelection()
        if customer_id is not None:
            idx = self.cust_combo.findData(customer_id)
            if idx >= 0:
                self.cust_combo.setCurrentIndex(idx)
        self.plate_edit.clear()
        self.vin_edit.clear()
        self.brand_edit.clear()
        self.model_edit.clear()
        self.reg_date_edit.setDate(QDate.currentDate())
        self.fuel_combo.setCurrentIndex(0)
        self.cc_spin.setValue(1600)
        self.notes_table.setRowCount(0)
        self.odo_table.setRowCount(0)
        self.hist_table.setRowCount(0)

    def _on_select_vehicle(self) -> None:
        row = self.table.currentRow()
        if row < 0:
            return
        vid = self.table.item(row, 0).data(Qt.ItemDataRole.UserRole)
        self._load_vehicle(vid)

    def _load_vehicle(self, vid: int) -> None:
        v = get_vehicle(vid)
        if not v:
            return
        self.selected_vehicle_id = v.id
        idx = self.cust_combo.findData(v.customer_id)
        if idx >= 0:
            self.cust_combo.setCurrentIndex(idx)
        self.plate_edit.setText(v.plate_number)
        self.vin_edit.setText(v.vin)
        self.brand_edit.setText(v.brand)
        self.model_edit.setText(v.model)
        self.reg_date_edit.setDate(QDate(v.first_reg_date.year, v.first_reg_date.month, v.first_reg_date.day))
        fidx = self.fuel_combo.findText(v.fuel_type)
        if fidx >= 0:
            self.fuel_combo.setCurrentIndex(fidx)
        self.cc_spin.setValue(v.engine_cc)

        self._refresh_notes()
        self._refresh_history(v)

    def _save_vehicle(self) -> None:
        qd = self.reg_date_edit.date()
        reg_dt = date(qd.year(), qd.month(), qd.day())
        cid = self.cust_combo.currentData()
        if cid is None:
            QMessageBox.warning(self, "Σφάλμα", "Επιλέξτε πελάτη.")
            return
        try:
            if self.selected_vehicle_id is None:
                v = create_vehicle(
                    self.current_user, cid, self.plate_edit.text(), self.vin_edit.text(),
                    self.brand_edit.text(), self.model_edit.text(), reg_dt,
                    self.fuel_combo.currentText(), self.cc_spin.value(),
                )
                msg = f"Το όχημα «{v.plate_number}» καταχωρίστηκε."
                self.selected_vehicle_id = v.id
            else:
                v = update_vehicle(
                    self.current_user, self.selected_vehicle_id, cid, self.plate_edit.text(),
                    self.vin_edit.text(), self.brand_edit.text(), self.model_edit.text(),
                    reg_dt, self.fuel_combo.currentText(), self.cc_spin.value(),
                )
                msg = f"Τα στοιχεία του οχήματος «{v.plate_number}» ενημερώθηκαν."
            QMessageBox.information(self, "Επιτυχία", msg)
            self.select_vehicle_by_id(v.id)
        except Exception as exc:
            QMessageBox.warning(self, "Σφάλμα Επικύρωσης", str(exc))

    def _export_pdf(self) -> None:
        if self.selected_vehicle_id is None:
            QMessageBox.information(self, "Επιλογή", "Επιλέξτε πρώτα ένα όχημα.")
            return
        try:
            pdf = generate_vehicle_pdf(self.selected_vehicle_id)
            open_file_in_os(pdf)
            QMessageBox.information(self, "PDF", f"Η καρτέλα οχήματος αποθηκεύτηκε στο:\n{pdf}")
        except Exception as exc:
            QMessageBox.warning(self, "Σφάλμα PDF", str(exc))

    def _open_new_wo_for_vehicle(self) -> None:
        if self.selected_vehicle_id is None:
            return
        self.navigate_cb("workorders", {"action": "new", "vehicle_id": self.selected_vehicle_id})

    # Notes logic (Π4.1, Π4.2)
    def _refresh_notes(self) -> None:
        self.selected_note_id = None
        self._update_note_buttons(None)
        if self.selected_vehicle_id is None:
            self.notes_table.setRowCount(0)
            return
        notes = list_notes(self.selected_vehicle_id)
        self.notes_table.setRowCount(len(notes))
        for i, n in enumerate(notes):
            it = QTableWidgetItem(str(n.id))
            it.setData(Qt.ItemDataRole.UserRole, (n.id, n.status, n.text))
            status_txt = "🔒 Οριστική" if n.status == NoteStatus.FINAL.value else "✎ Προσωρινή"
            st_item = QTableWidgetItem(status_txt)
            st_item.setForeground(QColor("#166534") if n.status == NoteStatus.FINAL.value else QColor("#92400E"))
            self.notes_table.setItem(i, 0, it)
            self.notes_table.setItem(i, 1, st_item)
            self.notes_table.setItem(i, 2, QTableWidgetItem(n.created_at.strftime("%d/%m/%Y %H:%M")))
            self.notes_table.setItem(i, 3, QTableWidgetItem(n.author.full_name if n.author else "—"))
            self.notes_table.setItem(i, 4, QTableWidgetItem(n.text))
        self.notes_table.resizeColumnsToContents()
        self.notes_table.horizontalHeader().setStretchLastSection(True)

    def _on_select_note(self) -> None:
        row = self.notes_table.currentRow()
        if row < 0:
            self.selected_note_id = None
            self._update_note_buttons(None)
            return
        nid, status, text = self.notes_table.item(row, 0).data(Qt.ItemDataRole.UserRole)
        self.selected_note_id = nid
        self.note_text.setPlainText(text)
        self._update_note_buttons(status)

    def _update_note_buttons(self, status: str | None) -> None:
        is_draft = status == NoteStatus.DRAFT.value
        self.note_edit_btn.setEnabled(is_draft)
        self.note_del_btn.setEnabled(is_draft)
        self.note_final_btn.setEnabled(is_draft)

    def _add_note(self) -> None:
        if self.selected_vehicle_id is None:
            QMessageBox.information(self, "Επιλογή", "Επιλέξτε πρώτα ένα όχημα.")
            return
        try:
            add_note(self.current_user, self.selected_vehicle_id, self.note_text.toPlainText())
            self.note_text.clear()
            self._refresh_notes()
        except Exception as exc:
            QMessageBox.warning(self, "Σφάλμα", str(exc))

    def _update_note(self) -> None:
        if self.selected_note_id is None:
            return
        try:
            update_note(self.current_user, self.selected_note_id, self.note_text.toPlainText())
            self._refresh_notes()
            QMessageBox.information(self, "Επιτυχία", "Η προσωρινή σημείωση ενημερώθηκε.")
        except Exception as exc:
            QMessageBox.warning(self, "Σφάλμα", str(exc))

    def _delete_note(self) -> None:
        if self.selected_note_id is None:
            return
        if QMessageBox.question(self, "Διαγραφή", "Να διαγραφεί η προσωρινή σημείωση;") != QMessageBox.StandardButton.Yes:
            return
        try:
            delete_note(self.current_user, self.selected_note_id)
            self.note_text.clear()
            self._refresh_notes()
        except Exception as exc:
            QMessageBox.warning(self, "Σφάλμα", str(exc))

    def _finalize_note(self) -> None:
        if self.selected_note_id is None:
            return
        if QMessageBox.question(
            self,
            "Οριστικοποίηση Σημείωσης",
            "Η σημείωση θα γίνει Οριστική και δεν θα μπορεί πλέον να επεξεργαστεί ή να διαγραφεί.\nΣυνέχεια;",
        ) != QMessageBox.StandardButton.Yes:
            return
        try:
            finalize_note(self.current_user, self.selected_note_id)
            self._refresh_notes()
            QMessageBox.information(self, "Οριστική", "Η σημείωση κλειδώθηκε οριστικά.")
        except Exception as exc:
            QMessageBox.warning(self, "Σφάλμα", str(exc))

    def _refresh_history(self, vehicle) -> None:
        odo = get_odometer_history(vehicle.id)
        self.odo_table.setRowCount(len(odo))
        for i, r in enumerate(odo):
            self.odo_table.setItem(i, 0, QTableWidgetItem(f"#{r['work_order_id']}"))
            self.odo_table.setItem(i, 1, QTableWidgetItem(fmt_date(r["entry_date"])))
            self.odo_table.setItem(i, 2, QTableWidgetItem(f"{r['odometer_km']:,} km".replace(",", ".")))
            d_txt = f"{r['delta_km']:+,} km".replace(",", ".") if r["delta_km"] is not None else "—"
            d_item = QTableWidgetItem(("⚠ " if r["decreased"] else "") + d_txt)
            if r["decreased"]:
                d_item.setForeground(QColor("#DC2626"))
            self.odo_table.setItem(i, 3, d_item)
            rpm = f"{r['km_per_month']:.1f}".replace(".", ",") if r["km_per_month"] is not None else "—"
            self.odo_table.setItem(i, 4, QTableWidgetItem(rpm))
            self.odo_table.setItem(i, 5, QTableWidgetItem(r["justification"] or "—"))
        self.odo_table.resizeColumnsToContents()

        self.hist_table.setRowCount(len(vehicle.work_orders))
        for i, wo in enumerate(vehicle.work_orders):
            it = QTableWidgetItem(f"#{wo.id}")
            it.setData(Qt.ItemDataRole.UserRole, wo.id)
            self.hist_table.setItem(i, 0, it)
            self.hist_table.setItem(i, 1, QTableWidgetItem(fmt_date(wo.entry_date)))
            self.hist_table.setItem(i, 2, QTableWidgetItem(fmt_date(wo.exit_date)))
            self.hist_table.setItem(i, 3, QTableWidgetItem(wo.mechanic.full_name if wo.mechanic else "—"))
            self.hist_table.setItem(i, 4, QTableWidgetItem(wo.complaint[:50]))
            self.hist_table.setItem(i, 5, QTableWidgetItem(fmt_eur(wo.grand_total)))
            self.hist_table.setItem(i, 6, QTableWidgetItem(wo.status_label))
        self.hist_table.resizeColumnsToContents()

    def _open_history_wo(self) -> None:
        row = self.hist_table.currentRow()
        if row < 0:
            return
        wo_id = self.hist_table.item(row, 0).data(Qt.ItemDataRole.UserRole)
        self.navigate_cb("workorders", {"work_order_id": wo_id})


# ==============================================================================
# ΟΘ-05: ΔΕΛΤΙΟ ΕΡΓΑΣΙΑΣ
# ==============================================================================
class WorkOrdersPage(QWidget):
    def __init__(self, current_user: User):
        super().__init__()
        self.current_user = current_user
        self.can_open_close = current_user.role in (Role.OWNER.value, Role.RECEPTION.value)
        self.can_edit_tech = current_user.role in (Role.OWNER.value, Role.MECHANIC.value)
        self.selected_wo_id: int | None = None
        self.current_wo: WorkOrder | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(10)
        layout.addLayout(_page_header(
            "ΟΘ-05 Δελτία Εργασίας",
            "Άνοιγμα, διάγνωση, πρότυπα, ανταλλακτικά, φωτογραφίες (≤ 5 MB), ΦΠΑ 24% (Decimal) και αποστολή PDF.",
        ))

        top = QHBoxLayout()
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Αναζήτηση με πινακίδα, πελάτη, ΑΦΜ, βλάβη ή αρ. παραστατικού...")
        self.search_edit.textChanged.connect(self.refresh)
        self.status_filter = QComboBox()
        self.status_filter.addItem("Όλα τα δελτία", None)
        self.status_filter.addItem("Εκκρεμή", WorkOrderStatus.PENDING.value)
        self.status_filter.addItem("Κλειστά", WorkOrderStatus.CLOSED.value)
        self.status_filter.currentIndexChanged.connect(self.refresh)

        self.new_wo_btn = QPushButton("+ Νέο Δελτίο Εργασίας")
        self.new_wo_btn.setProperty("class", "primaryBtn")
        self.new_wo_btn.setEnabled(self.can_open_close)
        self.new_wo_btn.clicked.connect(lambda: self.open_new_dialog(None))

        top.addWidget(self.search_edit, 1)
        top.addWidget(self.status_filter)
        top.addWidget(self.new_wo_btn)
        layout.addLayout(top)

        splitter = QSplitter(Qt.Orientation.Horizontal)

        # Αριστερά: Λίστα δελτίων
        self.table = _make_readonly_table(["Αρ.", "Πινακίδα", "Πελάτης", "Είσοδος", "Κατάσταση", "Σύνολο"])
        self.table.itemSelectionChanged.connect(self._on_select)
        splitter.addWidget(self.table)

        # Δεξιά: Λεπτομέρειες επιλεγμένου δελτίου
        detail = QWidget()
        dl = QVBoxLayout(detail)
        dl.setContentsMargins(8, 0, 0, 0)
        dl.setSpacing(8)

        # Header Card
        hdr_frame = QFrame()
        hdr_frame.setProperty("class", "card")
        hl = QHBoxLayout(hdr_frame)
        hl.setContentsMargins(12, 8, 12, 8)
        self.hdr_info = QLabel("Επιλέξτε ένα δελτίο εργασίας από τη λίστα.")
        self.hdr_info.setWordWrap(True)
        self.status_badge = QLabel("")
        hl.addWidget(self.hdr_info, 1)
        hl.addWidget(self.status_badge)
        dl.addWidget(hdr_frame)

        # Tabs
        self.tabs = QTabWidget()

        # Tab 1: Τεχνικά
        tab_tech = QWidget()
        t_lay = QVBoxLayout(tab_tech)
        t_form = QFormLayout()

        self.complaint_view = QPlainTextEdit()
        self.complaint_view.setReadOnly(True)
        self.complaint_view.setFixedHeight(52)

        odo_row = QHBoxLayout()
        self.odo_spin = QSpinBox()
        self.odo_spin.setRange(0, 9_999_999)
        self.odo_spin.setSuffix(" km")
        self.odo_just_edit = QLineEdit()
        self.odo_just_edit.setPlaceholderText("Αιτιολόγηση αν km < προηγούμενα (≥ 5 χαρ.)")
        odo_row.addWidget(self.odo_spin)
        odo_row.addWidget(self.odo_just_edit, 1)

        self.mech_combo = QComboBox()

        self.tpl_row_widget = QWidget()
        tpl_row = QHBoxLayout(self.tpl_row_widget)
        tpl_row.setContentsMargins(0, 0, 0, 0)
        self.tpl_combo = QComboBox()
        self.apply_tpl_btn = QPushButton("Εφαρμογή Προτύπου")
        self.apply_tpl_btn.clicked.connect(self._apply_template)
        tpl_row.addWidget(self.tpl_combo, 1)
        tpl_row.addWidget(self.apply_tpl_btn)

        self.diag_edit = QPlainTextEdit()
        self.diag_edit.setFixedHeight(62)
        self.tasks_edit = QPlainTextEdit()
        self.tasks_edit.setFixedHeight(80)

        self.hours_spin = QDoubleSpinBox()
        self.hours_spin.setRange(0.0, 500.0)
        self.hours_spin.setSingleStep(0.25)
        self.hours_spin.setDecimals(2)
        self.hours_spin.setSuffix(" ώρες")

        t_form.addRow("Βλάβη Πελάτη:", self.complaint_view)
        t_form.addRow("Χιλιόμετρα:", odo_row)
        t_form.addRow("Μηχανικός:", self.mech_combo)
        t_form.addRow("Πρότυπο Service:", self.tpl_row_widget)
        t_form.addRow("Διάγνωση:", self.diag_edit)
        t_form.addRow("Εργασίες:", self.tasks_edit)
        t_form.addRow("Ώρες Εργασίας:", self.hours_spin)
        t_lay.addLayout(t_form)

        self.save_tech_btn = QPushButton("Αποθήκευση Τεχνικών Στοιχείων")
        self.save_tech_btn.setProperty("class", "primaryBtn")
        self.save_tech_btn.clicked.connect(self._save_tech)
        t_lay.addWidget(self.save_tech_btn, alignment=Qt.AlignmentFlag.AlignRight)
        self.tabs.addTab(tab_tech, "Διάγνωση & Εργασίες")

        # Tab 2: Ανταλλακτικά
        tab_parts = QWidget()
        pl = QVBoxLayout(tab_parts)
        self.parts_table = _make_readonly_table(["Κωδικός", "Περιγραφή", "Ποσ.", "Τιμή Μον.", "Σύνολο"])
        pl.addWidget(self.parts_table, 1)
        p_btns = QHBoxLayout()
        self.add_part_btn = QPushButton("+ Προσθήκη Ανταλλακτικού")
        self.add_part_btn.clicked.connect(self._add_part)
        self.rem_part_btn = QPushButton("Αφαίρεση Επιλεγμένου")
        self.rem_part_btn.setProperty("class", "dangerBtn")
        self.rem_part_btn.clicked.connect(self._remove_part)
        p_btns.addWidget(self.add_part_btn)
        p_btns.addWidget(self.rem_part_btn)
        p_btns.addStretch()
        pl.addLayout(p_btns)
        self.tabs.addTab(tab_parts, "Ανταλλακτικά")

        # Tab 3: Φωτογραφίες (Π6.3)
        tab_photos = QWidget()
        phl = QVBoxLayout(tab_photos)
        self.photos_list = QListWidget()
        self.photos_list.setViewMode(QListWidget.ViewMode.IconMode)
        self.photos_list.setIconSize(QSize(128, 96))
        self.photos_list.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.photos_list.setSpacing(10)
        self.photos_list.doubleClicked.connect(self._preview_photo)
        phl.addWidget(self.photos_list, 1)
        ph_btns = QHBoxLayout()
        self.add_photo_btn = QPushButton("+ Επισύναψη Φωτογραφίας (JPEG/PNG ≤ 5 MB)")
        self.add_photo_btn.clicked.connect(self._upload_photo)
        self.del_photo_btn = QPushButton("Διαγραφή Φωτογραφίας")
        self.del_photo_btn.setProperty("class", "dangerBtn")
        self.del_photo_btn.clicked.connect(self._delete_photo)
        ph_btns.addWidget(self.add_photo_btn)
        ph_btns.addWidget(self.del_photo_btn)
        ph_btns.addStretch()
        phl.addLayout(ph_btns)
        self.tabs.addTab(tab_photos, "Φωτογραφίες")

        dl.addWidget(self.tabs, 1)

        # Totals card
        tot_frame = QFrame()
        tot_frame.setStyleSheet(
            "QFrame { background:#F8FAFC; border:1px solid #CBD2D9; border-radius:8px; padding:6px 10px; }"
        )
        tl = QGridLayout(tot_frame)
        self.lbl_labor = QLabel("0,00 €")
        self.lbl_parts = QLabel("0,00 €")
        self.lbl_net = QLabel("0,00 €")
        self.lbl_vat = QLabel("0,00 €")
        self.lbl_grand = QLabel("0,00 €")
        self.lbl_grand.setStyleSheet("font-size: 13pt; font-weight: 800; color: #1B3352;")
        self.lbl_email_info = QLabel("")
        self.lbl_email_info.setStyleSheet("color: #059669; font-size: 8.5pt;")

        tl.addWidget(QLabel("Εργασία:"), 0, 0)
        tl.addWidget(self.lbl_labor, 0, 1)
        tl.addWidget(QLabel("Ανταλλακτικά:"), 0, 2)
        tl.addWidget(self.lbl_parts, 0, 3)
        tl.addWidget(QLabel("Καθαρή:"), 1, 0)
        tl.addWidget(self.lbl_net, 1, 1)
        tl.addWidget(QLabel("ΦΠΑ 24%:"), 1, 2)
        tl.addWidget(self.lbl_vat, 1, 3)
        tl.addWidget(QLabel("<b>ΤΕΛΙΚΟ ΣΥΝΟΛΟ:</b>"), 0, 4, 2, 1, Qt.AlignmentFlag.AlignRight)
        tl.addWidget(self.lbl_grand, 0, 5, 2, 1, Qt.AlignmentFlag.AlignRight)
        tl.addWidget(self.lbl_email_info, 2, 0, 1, 6)
        dl.addWidget(tot_frame)

        # Action bar
        act_row = QHBoxLayout()
        self.close_btn = QPushButton("✓ Κλείσιμο Δελτίου")
        self.close_btn.setProperty("class", "successBtn")
        self.close_btn.clicked.connect(self._close_wo)
        self.pdf_btn = QPushButton("Εκτύπωση / PDF (Α4)")
        self.pdf_btn.clicked.connect(self._export_pdf)
        self.email_btn = QPushButton("✉ Αποστολή e-mail (Mock)")
        self.email_btn.setProperty("class", "primaryBtn")
        self.email_btn.clicked.connect(self._send_email_mock)
        act_row.addWidget(self.close_btn)
        act_row.addWidget(self.pdf_btn)
        act_row.addWidget(self.email_btn)
        dl.addLayout(act_row)

        splitter.addWidget(detail)
        splitter.setSizes([380, 620])
        layout.addWidget(splitter, 1)

        self._update_controls_state()
        self.refresh()

    def _reload_combos(self) -> None:
        self.mech_combo.clear()
        self.mech_combo.addItem("— Χωρίς ανάθεση —", None)
        for m in list_mechanics():
            self.mech_combo.addItem(m.full_name, m.id)

        self.tpl_combo.clear()
        for t in list_templates():
            self.tpl_combo.addItem(f"{t.name} ({t.estimated_hours:.2f} ώρες)".replace(".", ","), t.id)

    def refresh(self) -> None:
        self._reload_combos()
        status = self.status_filter.currentData()
        orders = list_work_orders(status=status, search=self.search_edit.text())
        self.table.setRowCount(len(orders))
        for i, wo in enumerate(orders):
            it = QTableWidgetItem(f"#{wo.id}")
            it.setData(Qt.ItemDataRole.UserRole, wo.id)
            st_item = QTableWidgetItem(wo.status_label)
            st_item.setForeground(QColor("#166534") if wo.is_closed else QColor("#92400E"))
            self.table.setItem(i, 0, it)
            self.table.setItem(i, 1, QTableWidgetItem(wo.vehicle.plate_number))
            self.table.setItem(i, 2, QTableWidgetItem(wo.vehicle.customer.full_name))
            self.table.setItem(i, 3, QTableWidgetItem(fmt_date(wo.entry_date)))
            self.table.setItem(i, 4, st_item)
            self.table.setItem(i, 5, QTableWidgetItem(fmt_eur(wo.grand_total)))
        self.table.resizeColumnsToContents()
        self.table.horizontalHeader().setStretchLastSection(True)

        if self.selected_wo_id is not None:
            for i in range(self.table.rowCount()):
                if self.table.item(i, 0).data(Qt.ItemDataRole.UserRole) == self.selected_wo_id:
                    self.table.selectRow(i)
                    break

    def select_work_order_by_id(self, wo_id: int) -> None:
        self.status_filter.setCurrentIndex(0)
        self.search_edit.clear()
        self.selected_wo_id = wo_id
        self.refresh()
        self._load_wo(wo_id)

    def open_new_dialog(self, default_vehicle_id: int | None = None) -> None:
        if not self.can_open_close:
            return
        vehicles = list_vehicles()
        if not vehicles:
            QMessageBox.warning(self, "Χωρίς Οχήματα", "Καταχωρίστε πρώτα ένα όχημα στην οθόνη ΟΘ-04.")
            return
        dlg = OpenWorkOrderDialog(vehicles, list_mechanics(), self, default_vehicle_id=default_vehicle_id)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        vals = dlg.values()
        try:
            wo = open_work_order(
                self.current_user,
                vals["vehicle_id"],
                vals["entry_date"],
                vals["odometer_km"],
                vals["odometer_justification"],
                vals["complaint"],
                vals["mechanic_id"],
            )
            self.select_work_order_by_id(wo.id)
            QMessageBox.information(self, "Επιτυχία", f"Το δελτίο #{wo.id} άνοιξε σε κατάσταση «Εκκρεμές».")
        except Exception as exc:
            QMessageBox.warning(self, "Σφάλμα", str(exc))

    def _on_select(self) -> None:
        row = self.table.currentRow()
        if row < 0:
            return
        wo_id = self.table.item(row, 0).data(Qt.ItemDataRole.UserRole)
        self._load_wo(wo_id)

    def _load_wo(self, wo_id: int) -> None:
        wo = get_work_order(wo_id)
        if wo is None:
            return
        self.selected_wo_id = wo.id
        self.current_wo = wo
        v = wo.vehicle
        c = v.customer

        receipt_txt = f" | Παραστατικό: {wo.receipt_type} {wo.receipt_number}" if wo.receipt_number else ""
        just_txt = f"<br><span style='color:#B45309'>⚠ Αιτιολόγηση km: {wo.odometer_justification}</span>" if wo.odometer_justification else ""
        self.hdr_info.setText(
            f"<b>Δελτίο #{wo.id}</b> — {v.plate_number} ({v.brand} {v.model}) | "
            f"Πελάτης: {c.full_name} ({c.email or 'χωρίς e-mail'})<br>"
            f"Είσοδος: {fmt_date(wo.entry_date)} | Έξοδος: {fmt_date(wo.exit_date)}{receipt_txt}{just_txt}"
        )

        if wo.is_closed:
            self.status_badge.setText("🔒 ΚΛΕΙΣΤΟ")
            self.status_badge.setProperty("class", "badgeClosed")
        else:
            self.status_badge.setText("● ΕΚΚΡΕΜΕΣ")
            self.status_badge.setProperty("class", "badgePending")
        self.status_badge.style().unpolish(self.status_badge)
        self.status_badge.style().polish(self.status_badge)

        self.complaint_view.setPlainText(wo.complaint)
        self.odo_spin.setValue(wo.odometer_km)
        self.odo_just_edit.setText(wo.odometer_justification)

        midx = self.mech_combo.findData(wo.mechanic_id)
        self.mech_combo.setCurrentIndex(midx if midx >= 0 else 0)

        self.diag_edit.setPlainText(wo.diagnosis)
        self.tasks_edit.setPlainText(wo.tasks)
        self.hours_spin.setValue(float(wo.labor_hours))

        # Parts table
        self.parts_table.setRowCount(len(wo.parts))
        for i, wp in enumerate(wo.parts):
            it = QTableWidgetItem(wp.spare_part.code)
            it.setData(Qt.ItemDataRole.UserRole, wp.id)
            self.parts_table.setItem(i, 0, it)
            self.parts_table.setItem(i, 1, QTableWidgetItem(wp.spare_part.description))
            self.parts_table.setItem(i, 2, QTableWidgetItem(str(wp.quantity)))
            self.parts_table.setItem(i, 3, QTableWidgetItem(fmt_eur(wp.unit_price_snapshot)))
            self.parts_table.setItem(i, 4, QTableWidgetItem(fmt_eur(wp.line_total())))
        self.parts_table.resizeColumnsToContents()

        # Photos list
        self.photos_list.clear()
        for ph in wo.photos:
            abs_path = BASE_DIR / ph.file_path
            item = QListWidgetItem(f"{ph.category}\n{ph.caption or abs_path.name}")
            item.setData(Qt.ItemDataRole.UserRole, (ph.id, str(abs_path), ph.caption, ph.category))
            if abs_path.exists():
                pix = QPixmap(str(abs_path)).scaled(128, 96, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                item.setIcon(QIcon(pix))
            self.photos_list.addItem(item)

        # Totals (live preview with current rate if pending; locked if closed!)
        rate = wo.applied_hourly_rate if wo.is_closed else get_settings().hourly_rate
        vat_rate = get_settings().vat_rate
        wo.applied_hourly_rate = rate
        net, vat, grand = wo.calculate_totals(vat_rate)
        self.lbl_labor.setText(f"{fmt_eur(wo.labor_subtotal())} ({wo.labor_hours:.2f}×{rate:.2f})".replace(".", ","))
        self.lbl_parts.setText(fmt_eur(wo.parts_subtotal()))
        self.lbl_net.setText(fmt_eur(net))
        self.lbl_vat.setText(fmt_eur(vat))
        self.lbl_grand.setText(fmt_eur(grand))

        if wo.email_sent_at:
            self.lbl_email_info.setText(
                f"✓ Τελευταία αποστολή e-mail: {wo.email_sent_at.strftime('%d/%m/%Y %H:%M')} προς {wo.email_sent_to}"
            )
        else:
            self.lbl_email_info.setText("")

        self._update_controls_state()

    def _update_controls_state(self) -> None:
        has_wo = self.current_wo is not None
        is_pending = has_wo and not self.current_wo.is_closed

        tech_enabled = is_pending and self.can_edit_tech
        for w in [
            self.odo_spin, self.odo_just_edit, self.mech_combo,
            self.tpl_combo, self.apply_tpl_btn, self.diag_edit,
            self.tasks_edit, self.hours_spin, self.save_tech_btn,
            self.add_part_btn, self.rem_part_btn,
        ]:
            w.setEnabled(tech_enabled)

        self.add_photo_btn.setEnabled(is_pending)
        self.del_photo_btn.setEnabled(is_pending)
        self.close_btn.setEnabled(is_pending and self.can_open_close)
        self.pdf_btn.setEnabled(has_wo)
        self.email_btn.setEnabled(has_wo and self.can_open_close)

    def _save_tech(self) -> None:
        if self.selected_wo_id is None:
            return
        try:
            wo = update_work_order_technical(
                self.current_user,
                self.selected_wo_id,
                self.diag_edit.toPlainText(),
                self.tasks_edit.toPlainText(),
                Decimal(f"{self.hours_spin.value():.2f}"),
                self.mech_combo.currentData(),
                self.odo_spin.value(),
                self.odo_just_edit.text(),
            )
            self.refresh()
            self._load_wo(wo.id)
            QMessageBox.information(self, "Επιτυχία", "Τα τεχνικά στοιχεία αποθηκεύτηκαν.")
        except Exception as exc:
            QMessageBox.warning(self, "Σφάλμα", str(exc))

    def _apply_template(self) -> None:
        if self.selected_wo_id is None:
            return
        tid = self.tpl_combo.currentData()
        if tid is None:
            return
        try:
            wo = apply_template(self.current_user, self.selected_wo_id, tid)
            self.refresh()
            self._load_wo(wo.id)
            QMessageBox.information(self, "Πρότυπο Εφαρμόστηκε", "Οι εργασίες, οι ώρες και τα ανταλλακτικά προστέθηκαν στο δελτίο.")
        except Exception as exc:
            QMessageBox.warning(self, "Σφάλμα", str(exc))

    def _add_part(self) -> None:
        if self.selected_wo_id is None:
            return
        parts = list_parts()
        if not parts:
            QMessageBox.warning(self, "Κατάλογος", "Δεν υπάρχουν καταχωρισμένα ανταλλακτικά.")
            return
        dlg = QuickPartSelectDialog(parts, self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        pid, qty = dlg.values()
        if pid is None:
            return
        try:
            wo = add_or_update_part(self.current_user, self.selected_wo_id, pid, qty)
            self.refresh()
            self._load_wo(wo.id)
        except Exception as exc:
            QMessageBox.warning(self, "Σφάλμα", str(exc))

    def _remove_part(self) -> None:
        row = self.parts_table.currentRow()
        if row < 0 or self.selected_wo_id is None:
            return
        wp_id = self.parts_table.item(row, 0).data(Qt.ItemDataRole.UserRole)
        try:
            wo = remove_part(self.current_user, self.selected_wo_id, wp_id)
            self.refresh()
            self._load_wo(wo.id)
        except Exception as exc:
            QMessageBox.warning(self, "Σφάλμα", str(exc))

    def _upload_photo(self) -> None:
        if self.selected_wo_id is None:
            return
        dlg = PhotoUploadDialog(self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        vals = dlg.values()
        try:
            attach_photo(self.current_user, self.selected_wo_id, vals["source_path"], vals["category"], vals["caption"])
            self._load_wo(self.selected_wo_id)
            QMessageBox.information(self, "Φωτογραφία", "Η φωτογραφία αποθηκεύτηκε στον φάκελο uploads/.")
        except Exception as exc:
            QMessageBox.warning(self, "Απόρριψη Αρχείου", str(exc))

    def _delete_photo(self) -> None:
        item = self.photos_list.currentItem()
        if item is None or self.selected_wo_id is None:
            return
        ph_id, _, _, _ = item.data(Qt.ItemDataRole.UserRole)
        if QMessageBox.question(self, "Διαγραφή", "Να διαγραφεί η επιλεγμένη φωτογραφία;") != QMessageBox.StandardButton.Yes:
            return
        try:
            delete_photo(self.current_user, ph_id)
            self._load_wo(self.selected_wo_id)
        except Exception as exc:
            QMessageBox.warning(self, "Σφάλμα", str(exc))

    def _preview_photo(self) -> None:
        item = self.photos_list.currentItem()
        if item is None:
            return
        _, path_str, cap, cat = item.data(Qt.ItemDataRole.UserRole)
        ImagePreviewDialog(Path(path_str), f"Φωτογραφία — {cat}", cap, self).exec()

    def _close_wo(self) -> None:
        if self.current_wo is None:
            return
        wo = self.current_wo
        rate = get_settings().hourly_rate
        wo.applied_hourly_rate = rate
        net, vat, grand = wo.calculate_totals(get_settings().vat_rate)
        summary = (
            f"Καθαρή Αξία: {fmt_eur(net)}\n"
            f"ΦΠΑ 24%: {fmt_eur(vat)}\n"
            f"ΤΕΛΙΚΟ ΣΥΝΟΛΟ: {fmt_eur(grand)}"
        )
        dlg = CloseWorkOrderDialog(wo.id, wo.entry_date, summary, self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        vals = dlg.values()
        try:
            closed = close_work_order(
                self.current_user, wo.id, vals["exit_date"], vals["receipt_type"], vals["receipt_number"]
            )
            self.refresh()
            self._load_wo(closed.id)
            QMessageBox.information(
                self,
                "Κλείσιμο Ολοκληρώθηκε",
                f"Το δελτίο #{closed.id} έκλεισε οριστικά.\nΤελικό Σύνολο: {fmt_eur(closed.grand_total)}",
            )
        except Exception as exc:
            QMessageBox.warning(self, "Σφάλμα", str(exc))

    def _export_pdf(self) -> None:
        if self.selected_wo_id is None:
            return
        try:
            pdf = generate_work_order_pdf(self.selected_wo_id)
            open_file_in_os(pdf)
            QMessageBox.information(self, "PDF", f"Το δελτίο εξήχθη σε Α4 PDF:\n{pdf}")
        except Exception as exc:
            QMessageBox.warning(self, "Σφάλμα PDF", str(exc))

    def _send_email_mock(self) -> None:
        if self.selected_wo_id is None:
            return
        try:
            pdf_path, msg = send_work_order_email_mock(self.current_user, self.selected_wo_id)
            self._load_wo(self.selected_wo_id)
            open_file_in_os(pdf_path)
            QMessageBox.information(self, "Εστάλη στον πελάτη", msg)
        except Exception as exc:
            QMessageBox.warning(self, "Σφάλμα Αποστολής e-mail", str(exc))


# ==============================================================================
# ΟΘ-06: ΠΡΟΤΥΠΑ ΕΡΓΑΣΙΩΝ
# ==============================================================================
class TemplatesPage(QWidget):
    def __init__(self, current_user: User, navigate_cb):
        super().__init__()
        self.current_user = current_user
        self.navigate_cb = navigate_cb
        self.can_edit = current_user.role in (Role.OWNER.value, Role.MECHANIC.value)
        self.selected_id: int | None = None
        self.draft_parts: list[tuple[int, str, str, int]] = []  # (part_id, code, desc, qty)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(10)
        layout.addLayout(_page_header(
            "ΟΘ-06 Πρότυπα Εργασιών",
            "Προκαθορισμένα πακέτα service (εργασίες, ώρες, ανταλλακτικά) — Π6.1 & Π6.2.",
        ))

        top = QHBoxLayout()
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Αναζήτηση προτύπου...")
        self.search_edit.textChanged.connect(self.refresh)
        top.addWidget(self.search_edit)

        self.new_btn = QPushButton("+ Νέο Πρότυπο")
        self.new_btn.setEnabled(self.can_edit)
        self.new_btn.clicked.connect(self._clear_form)
        top.addWidget(self.new_btn)

        photo_shortcut = QPushButton("Φωτογραφίες Οχήματος (ΟΘ-05)")
        photo_shortcut.clicked.connect(lambda: self.navigate_cb("workorders", {}))
        top.addWidget(photo_shortcut)
        layout.addLayout(top)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        self.table = _make_readonly_table(["ID", "Όνομα Προτύπου", "Ώρες", "Ανταλλακτικά"])
        self.table.itemSelectionChanged.connect(self._on_select)
        splitter.addWidget(self.table)

        form_grp = QGroupBox("Στοιχεία Προτύπου Εργασιών")
        fl = QVBoxLayout(form_grp)
        form = QFormLayout()
        self.name_edit = QLineEdit()
        self.hours_spin = QDoubleSpinBox()
        self.hours_spin.setRange(0.25, 100.0)
        self.hours_spin.setSingleStep(0.25)
        self.hours_spin.setDecimals(2)
        self.hours_spin.setValue(1.50)
        self.tasks_edit = QPlainTextEdit()
        self.tasks_edit.setFixedHeight(100)
        self.name_edit.setEnabled(self.can_edit)
        self.hours_spin.setEnabled(self.can_edit)
        self.tasks_edit.setEnabled(self.can_edit)
        form.addRow("Όνομα Προτύπου:*", self.name_edit)
        form.addRow("Προτεινόμενες Ώρες:*", self.hours_spin)
        form.addRow("Περιγραφή Εργασιών:*", self.tasks_edit)
        fl.addLayout(form)

        fl.addWidget(QLabel("Ανταλλακτικά Προτύπου:"))
        self.parts_table = _make_readonly_table(["Κωδικός", "Περιγραφή", "Ποσότητα"])
        fl.addWidget(self.parts_table, 1)

        p_btns = QHBoxLayout()
        self.add_p_btn = QPushButton("+ Προσθήκη Ανταλλακτικού")
        self.add_p_btn.setEnabled(self.can_edit)
        self.add_p_btn.clicked.connect(self._add_draft_part)
        self.rem_p_btn = QPushButton("Αφαίρεση")
        self.rem_p_btn.setEnabled(self.can_edit)
        self.rem_p_btn.clicked.connect(self._remove_draft_part)
        p_btns.addWidget(self.add_p_btn)
        p_btns.addWidget(self.rem_p_btn)
        p_btns.addStretch()
        fl.addLayout(p_btns)

        act = QHBoxLayout()
        self.save_btn = QPushButton("Αποθήκευση Προτύπου")
        self.save_btn.setProperty("class", "primaryBtn")
        self.save_btn.setEnabled(self.can_edit)
        self.save_btn.clicked.connect(self._save)
        self.del_btn = QPushButton("Διαγραφή Προτύπου")
        self.del_btn.setProperty("class", "dangerBtn")
        self.del_btn.setEnabled(self.can_edit)
        self.del_btn.clicked.connect(self._delete)
        act.addWidget(self.save_btn)
        act.addWidget(self.del_btn)
        fl.addLayout(act)

        splitter.addWidget(form_grp)
        splitter.setSizes([380, 560])
        layout.addWidget(splitter, 1)
        self.refresh()

    def refresh(self) -> None:
        templates = list_templates(self.search_edit.text())
        self.table.setRowCount(len(templates))
        for i, t in enumerate(templates):
            it = QTableWidgetItem(str(t.id))
            it.setData(Qt.ItemDataRole.UserRole, t.id)
            self.table.setItem(i, 0, it)
            self.table.setItem(i, 1, QTableWidgetItem(t.name))
            self.table.setItem(i, 2, QTableWidgetItem(f"{t.estimated_hours:.2f}".replace(".", ",")))
            self.table.setItem(i, 3, QTableWidgetItem(str(len(t.parts))))
        self.table.resizeColumnsToContents()
        self.table.horizontalHeader().setStretchLastSection(True)

    def _on_select(self) -> None:
        row = self.table.currentRow()
        if row < 0:
            return
        tid = self.table.item(row, 0).data(Qt.ItemDataRole.UserRole)
        t = get_template(tid)
        if not t:
            return
        self.selected_id = t.id
        self.name_edit.setText(t.name)
        self.hours_spin.setValue(float(t.estimated_hours))
        self.tasks_edit.setPlainText(t.tasks_description)
        self.draft_parts = [(tp.spare_part_id, tp.spare_part.code, tp.spare_part.description, tp.quantity) for tp in t.parts]
        self._render_draft_parts()

    def _render_draft_parts(self) -> None:
        self.parts_table.setRowCount(len(self.draft_parts))
        for i, (_, code, desc, qty) in enumerate(self.draft_parts):
            self.parts_table.setItem(i, 0, QTableWidgetItem(code))
            self.parts_table.setItem(i, 1, QTableWidgetItem(desc))
            self.parts_table.setItem(i, 2, QTableWidgetItem(str(qty)))
        self.parts_table.resizeColumnsToContents()

    def _add_draft_part(self) -> None:
        parts = list_parts()
        if not parts:
            return
        dlg = QuickPartSelectDialog(parts, self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        pid, qty = dlg.values()
        p = next((x for x in parts if x.id == pid), None)
        if p is None:
            return
        for idx, (ep_id, code, desc, eqty) in enumerate(self.draft_parts):
            if ep_id == pid:
                self.draft_parts[idx] = (ep_id, code, desc, eqty + qty)
                self._render_draft_parts()
                return
        self.draft_parts.append((p.id, p.code, p.description, qty))
        self._render_draft_parts()

    def _remove_draft_part(self) -> None:
        row = self.parts_table.currentRow()
        if row >= 0:
            self.draft_parts.pop(row)
            self._render_draft_parts()

    def _clear_form(self) -> None:
        self.selected_id = None
        self.table.clearSelection()
        self.name_edit.clear()
        self.hours_spin.setValue(1.50)
        self.tasks_edit.clear()
        self.draft_parts = []
        self._render_draft_parts()

    def _save(self) -> None:
        parts_payload = [(pid, qty) for pid, _, _, qty in self.draft_parts]
        try:
            if self.selected_id is None:
                t = create_template(
                    self.current_user, self.name_edit.text(),
                    self.tasks_edit.toPlainText(), Decimal(f"{self.hours_spin.value():.2f}"), parts_payload,
                )
                self.selected_id = t.id
                msg = f"Το πρότυπο «{t.name}» δημιουργήθηκε."
            else:
                t = update_template(
                    self.current_user, self.selected_id, self.name_edit.text(),
                    self.tasks_edit.toPlainText(), Decimal(f"{self.hours_spin.value():.2f}"), parts_payload,
                )
                msg = f"Το πρότυπο «{t.name}» ενημερώθηκε."
            self.refresh()
            QMessageBox.information(self, "Επιτυχία", msg)
        except Exception as exc:
            QMessageBox.warning(self, "Σφάλμα", str(exc))

    def _delete(self) -> None:
        if self.selected_id is None:
            return
        if QMessageBox.question(self, "Διαγραφή", "Να διαγραφεί το επιλεγμένο πρότυπο εργασιών;") != QMessageBox.StandardButton.Yes:
            return
        try:
            delete_template(self.current_user, self.selected_id)
            self._clear_form()
            self.refresh()
        except Exception as exc:
            QMessageBox.warning(self, "Σφάλμα", str(exc))


# ==============================================================================
# ΟΘ-07: ΚΑΤΑΛΟΓΟΣ ΑΝΤΑΛΛΑΚΤΙΚΩΝ & ΕΙΣΑΓΩΓΗ CSV
# ==============================================================================
class SparePartsPage(QWidget):
    def __init__(self, current_user: User):
        super().__init__()
        self.current_user = current_user
        self.can_edit = current_user.role in (Role.OWNER.value, Role.RECEPTION.value)
        self.selected_id: int | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(10)
        layout.addLayout(_page_header(
            "ΟΘ-07 Κατάλογος Ανταλλακτικών & CSV",
            "Διαχείριση τιμοκαταλόγου (τιμές χωρίς ΦΠΑ) και μαζική εισαγωγή/ενημέρωση UTF-8 CSV (Π7.1, Π7.2).",
        ))

        top = QHBoxLayout()
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Αναζήτηση με κωδικό, περιγραφή, κατασκευαστή ή μοντέλο...")
        self.search_edit.textChanged.connect(self.refresh)
        top.addWidget(self.search_edit, 1)

        self.csv_btn = QPushButton("📂 Εισαγωγή από CSV (UTF-8)")
        self.csv_btn.setProperty("class", "primaryBtn")
        self.csv_btn.setEnabled(self.can_edit)
        self.csv_btn.clicked.connect(self._import_csv)
        top.addWidget(self.csv_btn)

        sample_btn = QPushButton("Εξαγωγή Δείγματος CSV")
        sample_btn.clicked.connect(self._save_sample_csv)
        top.addWidget(sample_btn)

        new_btn = QPushButton("+ Νέο")
        new_btn.setEnabled(self.can_edit)
        new_btn.clicked.connect(self._clear_form)
        top.addWidget(new_btn)
        layout.addLayout(top)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        self.table = _make_readonly_table(["Κωδικός", "Περιγραφή", "Κατασκευαστής", "Συμβατά Μοντέλα", "Τιμή (χωρίς ΦΠΑ)"])
        self.table.itemSelectionChanged.connect(self._on_select)
        splitter.addWidget(self.table)

        form_grp = QGroupBox("Στοιχεία Ανταλλακτικού")
        form = QFormLayout(form_grp)
        self.code_edit = QLineEdit()
        self.desc_edit = QLineEdit()
        self.mfg_edit = QLineEdit()
        self.compat_edit = QLineEdit()
        self.price_spin = QDoubleSpinBox()
        self.price_spin.setRange(0.01, 99999.99)
        self.price_spin.setDecimals(2)
        self.price_spin.setSuffix(" €")
        self.price_spin.setValue(10.00)

        for w in [self.code_edit, self.desc_edit, self.mfg_edit, self.compat_edit, self.price_spin]:
            w.setEnabled(self.can_edit)

        form.addRow("Κωδικός (SKU):*", self.code_edit)
        form.addRow("Περιγραφή:*", self.desc_edit)
        form.addRow("Κατασκευαστής:*", self.mfg_edit)
        form.addRow("Συμβατά Μοντέλα:", self.compat_edit)
        form.addRow("Τιμή Μονάδας (€):*", self.price_spin)

        btns = QHBoxLayout()
        self.save_btn = QPushButton("Αποθήκευση")
        self.save_btn.setProperty("class", "primaryBtn")
        self.save_btn.setEnabled(self.can_edit)
        self.save_btn.clicked.connect(self._save)
        self.del_btn = QPushButton("Διαγραφή")
        self.del_btn.setProperty("class", "dangerBtn")
        self.del_btn.setEnabled(self.can_edit)
        self.del_btn.clicked.connect(self._delete)
        btns.addWidget(self.save_btn)
        btns.addWidget(self.del_btn)
        form.addRow(btns)

        note = QLabel(
            "Μορφή CSV (UTF-8):\n"
            "κωδικός,περιγραφή,κατασκευαστής,συμβατά μοντέλα,τιμή\n"
            "Οι αλλαγές τιμών δεν επηρεάζουν ήδη κλειστά δελτία εργασίας."
        )
        note.setStyleSheet("color: #616E7C; font-size: 8.5pt; padding-top: 8px;")
        note.setWordWrap(True)
        form.addRow(note)

        splitter.addWidget(form_grp)
        splitter.setSizes([610, 360])
        layout.addWidget(splitter, 1)
        self.refresh()

    def refresh(self) -> None:
        parts = list_parts(self.search_edit.text())
        self.table.setRowCount(len(parts))
        for i, p in enumerate(parts):
            it = QTableWidgetItem(p.code)
            it.setData(Qt.ItemDataRole.UserRole, (p.id, p.code, p.description, p.manufacturer, p.compatible_models, float(p.unit_price)))
            self.table.setItem(i, 0, it)
            self.table.setItem(i, 1, QTableWidgetItem(p.description))
            self.table.setItem(i, 2, QTableWidgetItem(p.manufacturer))
            self.table.setItem(i, 3, QTableWidgetItem(p.compatible_models))
            self.table.setItem(i, 4, QTableWidgetItem(fmt_eur(p.unit_price)))
        self.table.resizeColumnsToContents()
        self.table.horizontalHeader().setStretchLastSection(True)

    def _on_select(self) -> None:
        row = self.table.currentRow()
        if row < 0:
            return
        pid, code, desc, mfg, compat, price = self.table.item(row, 0).data(Qt.ItemDataRole.UserRole)
        self.selected_id = pid
        self.code_edit.setText(code)
        self.desc_edit.setText(desc)
        self.mfg_edit.setText(mfg)
        self.compat_edit.setText(compat)
        self.price_spin.setValue(price)

    def _clear_form(self) -> None:
        self.selected_id = None
        self.table.clearSelection()
        self.code_edit.clear()
        self.desc_edit.clear()
        self.mfg_edit.clear()
        self.compat_edit.clear()
        self.price_spin.setValue(10.00)

    def _save(self) -> None:
        try:
            if self.selected_id is None:
                p = create_part(
                    self.current_user, self.code_edit.text(), self.desc_edit.text(),
                    self.mfg_edit.text(), self.compat_edit.text(), Decimal(f"{self.price_spin.value():.2f}"),
                )
                self.selected_id = p.id
                msg = f"Το ανταλλακτικό «{p.code}» προστέθηκε."
            else:
                p = update_part(
                    self.current_user, self.selected_id, self.code_edit.text(), self.desc_edit.text(),
                    self.mfg_edit.text(), self.compat_edit.text(), Decimal(f"{self.price_spin.value():.2f}"),
                )
                msg = f"Το ανταλλακτικό «{p.code}» ενημερώθηκε."
            self.refresh()
            QMessageBox.information(self, "Επιτυχία", msg)
        except Exception as exc:
            QMessageBox.warning(self, "Σφάλμα", str(exc))

    def _delete(self) -> None:
        if self.selected_id is None:
            return
        if QMessageBox.question(self, "Διαγραφή", "Να διαγραφεί το επιλεγμένο ανταλλακτικό;") != QMessageBox.StandardButton.Yes:
            return
        try:
            delete_part(self.current_user, self.selected_id)
            self._clear_form()
            self.refresh()
        except Exception as exc:
            QMessageBox.warning(self, "Σφάλμα", str(exc))

    def _import_csv(self) -> None:
        start_dir = str(BASE_DIR)
        path, _ = QFileDialog.getOpenFileName(self, "Επιλογή Αρχείου CSV (UTF-8)", start_dir, "CSV Files (*.csv)")
        if not path:
            return
        try:
            report = import_spare_parts_csv(self.current_user, path)
            self.refresh()
            CsvImportReportDialog(report, self).exec()
        except Exception as exc:
            QMessageBox.warning(self, "Σφάλμα Εισαγωγής CSV", str(exc))

    def _save_sample_csv(self) -> None:
        src = BASE_DIR / "sample_parts.csv"
        dest, _ = QFileDialog.getSaveFileName(self, "Αποθήκευση Δείγματος CSV", str(src), "CSV Files (*.csv)")
        if not dest:
            return
        try:
            if src.exists():
                shutil.copy2(src, dest)
            else:
                Path(dest).write_text(
                    "κωδικός,περιγραφή,κατασκευαστής,συμβατά μοντέλα,τιμή\n"
                    "SPK-PLG-05,Μπουζί ιριδίου (σετ 4),NGK,Toyota Corolla,34.00\n",
                    encoding="utf-8",
                )
            QMessageBox.information(self, "Εξαγωγή", f"Αποθηκεύτηκε δείγμα CSV στο:\n{dest}")
        except Exception as exc:
            QMessageBox.warning(self, "Σφάλμα", str(exc))


# ==============================================================================
# ΟΘ-08: ΠΟΛΥΚΡΙΤΗΡΙΑΚΗ ΑΝΑΖΗΤΗΣΗ
# ==============================================================================
class SearchPage(QWidget):
    def __init__(self, current_user: User, navigate_cb):
        super().__init__()
        self.current_user = current_user
        self.navigate_cb = navigate_cb
        self.last_rows: list[dict] = []
        self.last_summary: str = ""

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(10)
        layout.addLayout(_page_header(
            "ΟΘ-08 Πολυκριτηριακή Αναζήτηση",
            "Συνδυαστικά φίλτρα (AND) σε πελάτες, οχήματα και δελτία εργασίας (Π8.1, Π8.2).",
        ))

        f_grp = QGroupBox("Κριτήρια Αναζήτησης")
        grid = QGridLayout(f_grp)

        self.plate_edit = QLineEdit()
        self.vin_edit = QLineEdit()
        self.cust_edit = QLineEdit()
        self.cust_edit.setPlaceholderText("Όνομα ή ΑΦΜ")
        self.brand_edit = QLineEdit()
        self.model_edit = QLineEdit()
        self.task_edit = QLineEdit()
        self.task_edit.setPlaceholderText("π.χ. λάδια, φρένα")
        self.part_edit = QLineEdit()
        self.part_edit.setPlaceholderText("Κωδικός ή περιγραφή")
        self.mech_edit = QLineEdit()

        self.from_cb = QCheckBox("Από:")
        self.date_from = QDateEdit(QDate.currentDate().addMonths(-2))
        self.date_from.setCalendarPopup(True)
        self.date_from.setDisplayFormat("dd/MM/yyyy")
        self.date_from.setEnabled(False)
        self.from_cb.toggled.connect(self.date_from.setEnabled)

        self.to_cb = QCheckBox("Έως:")
        self.date_to = QDateEdit(QDate.currentDate())
        self.date_to.setCalendarPopup(True)
        self.date_to.setDisplayFormat("dd/MM/yyyy")
        self.date_to.setEnabled(False)
        self.to_cb.toggled.connect(self.date_to.setEnabled)

        grid.addWidget(QLabel("Πινακίδα:"), 0, 0)
        grid.addWidget(self.plate_edit, 0, 1)
        grid.addWidget(QLabel("VIN:"), 0, 2)
        grid.addWidget(self.vin_edit, 0, 3)
        grid.addWidget(QLabel("Πελάτης / ΑΦΜ:"), 0, 4)
        grid.addWidget(self.cust_edit, 0, 5)

        grid.addWidget(QLabel("Μάρκα:"), 1, 0)
        grid.addWidget(self.brand_edit, 1, 1)
        grid.addWidget(QLabel("Μοντέλο:"), 1, 2)
        grid.addWidget(self.model_edit, 1, 3)
        grid.addWidget(QLabel("Εργασία / Βλάβη:"), 1, 4)
        grid.addWidget(self.task_edit, 1, 5)

        grid.addWidget(QLabel("Ανταλλακτικό:"), 2, 0)
        grid.addWidget(self.part_edit, 2, 1)
        grid.addWidget(QLabel("Μηχανικός:"), 2, 2)
        grid.addWidget(self.mech_edit, 2, 3)
        df_row = QHBoxLayout()
        df_row.addWidget(self.from_cb)
        df_row.addWidget(self.date_from)
        df_row.addWidget(self.to_cb)
        df_row.addWidget(self.date_to)
        grid.addLayout(df_row, 2, 4, 1, 2)

        btns = QHBoxLayout()
        run_btn = QPushButton("🔍 Αναζήτηση")
        run_btn.setProperty("class", "primaryBtn")
        run_btn.clicked.connect(lambda: self._run_search(allow_empty=False))
        all_btn = QPushButton("Εμφάνιση Όλων")
        all_btn.clicked.connect(lambda: self._run_search(allow_empty=True))
        clear_btn = QPushButton("Καθαρισμός")
        clear_btn.clicked.connect(self._clear)
        self.pdf_btn = QPushButton("Εκτύπωση Αποτελεσμάτων (PDF)")
        self.pdf_btn.clicked.connect(self._export_pdf)
        btns.addWidget(run_btn)
        btns.addWidget(all_btn)
        btns.addWidget(clear_btn)
        btns.addStretch()
        btns.addWidget(self.pdf_btn)
        grid.addLayout(btns, 3, 0, 1, 6)
        layout.addWidget(f_grp)

        self.count_label = QLabel("Επιλέξτε κριτήρια και πατήστε «Αναζήτηση».")
        self.count_label.setStyleSheet("font-weight: 600; color: #52606D;")
        layout.addWidget(self.count_label)

        self.table = _make_readonly_table([
            "Δελτίο", "Πινακίδα", "Πελάτης", "ΑΦΜ", "Μάρκα / Μοντέλο",
            "Είσοδος", "Χιλιόμετρα", "Μηχανικός", "Σύνολο", "Κατάσταση",
        ])
        self.table.setSortingEnabled(True)
        self.table.doubleClicked.connect(self._open_selected)
        layout.addWidget(self.table, 1)

        open_row = QHBoxLayout()
        open_v_btn = QPushButton("Άνοιγμα Οχήματος (ΟΘ-04)")
        open_v_btn.clicked.connect(self._open_vehicle)
        open_wo_btn = QPushButton("Άνοιγμα Δελτίου (ΟΘ-05)")
        open_wo_btn.clicked.connect(self._open_selected)
        open_row.addWidget(open_v_btn)
        open_row.addWidget(open_wo_btn)
        open_row.addStretch()
        layout.addLayout(open_row)

    def _run_search(self, allow_empty: bool) -> None:
        df = None
        if self.from_cb.isChecked():
            qd = self.date_from.date()
            df = date(qd.year(), qd.month(), qd.day())
        dt = None
        if self.to_cb.isChecked():
            qd = self.date_to.date()
            dt = date(qd.year(), qd.month(), qd.day())

        try:
            rows = search_records(
                plate=self.plate_edit.text(),
                vin=self.vin_edit.text(),
                customer=self.cust_edit.text(),
                brand=self.brand_edit.text(),
                model=self.model_edit.text(),
                task=self.task_edit.text(),
                part=self.part_edit.text(),
                mechanic=self.mech_edit.text(),
                date_from=df,
                date_to=dt,
                allow_empty=allow_empty,
            )
        except Exception as exc:
            QMessageBox.warning(self, "Κριτήρια Αναζήτησης", str(exc))
            return

        self.last_rows = rows
        parts_desc = []
        for label, val in [
            ("Πινακίδα", self.plate_edit.text()), ("VIN", self.vin_edit.text()),
            ("Πελάτης", self.cust_edit.text()), ("Μάρκα", self.brand_edit.text()),
            ("Μοντέλο", self.model_edit.text()), ("Εργασία", self.task_edit.text()),
            ("Ανταλλακτικό", self.part_edit.text()), ("Μηχανικός", self.mech_edit.text()),
        ]:
            if val.strip():
                parts_desc.append(f"{label}: {val.strip()}")
        if df:
            parts_desc.append(f"Από: {fmt_date(df)}")
        if dt:
            parts_desc.append(f"Έως: {fmt_date(dt)}")
        self.last_summary = ", ".join(parts_desc) or "Όλες οι εγγραφές"

        self.table.setSortingEnabled(False)
        self.table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            it = QTableWidgetItem(f"#{r['work_order_id']}" if r["work_order_id"] else "—")
            it.setData(Qt.ItemDataRole.UserRole, (r["work_order_id"], r["vehicle_id"]))
            self.table.setItem(i, 0, it)
            self.table.setItem(i, 1, QTableWidgetItem(r["plate_number"]))
            self.table.setItem(i, 2, QTableWidgetItem(r["customer_name"]))
            self.table.setItem(i, 3, QTableWidgetItem(r["customer_afm"]))
            self.table.setItem(i, 4, QTableWidgetItem(r["brand_model"]))
            self.table.setItem(i, 5, QTableWidgetItem(fmt_date(r["entry_date"])))
            km_txt = f"{r['odometer_km']:,} km".replace(",", ".") if r["odometer_km"] is not None else "—"
            self.table.setItem(i, 6, QTableWidgetItem(km_txt))
            self.table.setItem(i, 7, QTableWidgetItem(r["mechanic_name"]))
            self.table.setItem(i, 8, QTableWidgetItem(fmt_eur(r["grand_total"])))
            self.table.setItem(i, 9, QTableWidgetItem(r["status_label"]))
        self.table.setSortingEnabled(True)
        self.table.resizeColumnsToContents()
        self.table.horizontalHeader().setStretchLastSection(True)

        if rows:
            self.count_label.setText(f"Βρέθηκαν {len(rows)} εγγραφές.")
        else:
            self.count_label.setText("Δεν βρέθηκαν αποτελέσματα.")

    def _clear(self) -> None:
        for e in [
            self.plate_edit, self.vin_edit, self.cust_edit, self.brand_edit,
            self.model_edit, self.task_edit, self.part_edit, self.mech_edit,
        ]:
            e.clear()
        self.from_cb.setChecked(False)
        self.to_cb.setChecked(False)
        self.table.setRowCount(0)
        self.last_rows = []
        self.count_label.setText("Επιλέξτε κριτήρια και πατήστε «Αναζήτηση».")

    def _open_selected(self) -> None:
        row = self.table.currentRow()
        if row < 0:
            return
        wo_id, vid = self.table.item(row, 0).data(Qt.ItemDataRole.UserRole)
        if wo_id is not None:
            self.navigate_cb("workorders", {"work_order_id": wo_id})
        else:
            self.navigate_cb("vehicles", {"vehicle_id": vid})

    def _open_vehicle(self) -> None:
        row = self.table.currentRow()
        if row < 0:
            return
        _, vid = self.table.item(row, 0).data(Qt.ItemDataRole.UserRole)
        self.navigate_cb("vehicles", {"vehicle_id": vid})

    def _export_pdf(self) -> None:
        if not self.last_rows:
            QMessageBox.information(self, "Εκτύπωση", "Δεν υπάρχουν αποτελέσματα προς εκτύπωση.")
            return
        try:
            pdf = generate_search_results_pdf(self.last_rows, self.last_summary)
            open_file_in_os(pdf)
            QMessageBox.information(self, "PDF", f"Η λίστα αποτελεσμάτων αποθηκεύτηκε στο:\n{pdf}")
        except Exception as exc:
            QMessageBox.warning(self, "Σφάλμα PDF", str(exc))


# ==============================================================================
# ΟΘ-09: ΔΙΑΧΕΙΡΙΣΗ ΧΡΗΣΤΩΝ & ΡΥΘΜΙΣΕΙΣ (ΜΟΝΟ ΙΔΙΟΚΤΗΤΗΣ)
# ==============================================================================
class SettingsPage(QWidget):
    def __init__(self, current_user: User, on_settings_updated):
        super().__init__()
        self.current_user = current_user
        self.on_settings_updated = on_settings_updated
        self.selected_user_id: int | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(10)
        layout.addLayout(_page_header(
            "ΟΘ-09 Διαχείριση Χρηστών & Ρυθμίσεις",
            "Αποκλειστική πρόσβαση Ιδιοκτήτη: ωριαία χρέωση, λογαριασμοί χρηστών (bcrypt) και στοιχεία συνεργείου (Π10.2, Π10.3).",
        ))

        tabs = QTabWidget()

        # Tab 1: Ρυθμίσεις & Ωριαία χρέωση
        tab_shop = QWidget()
        sl = QVBoxLayout(tab_shop)
        s_form = QFormLayout()
        self.rate_spin = QDoubleSpinBox()
        self.rate_spin.setRange(1.00, 500.00)
        self.rate_spin.setDecimals(2)
        self.rate_spin.setSuffix(" € / ώρα (χωρίς ΦΠΑ)")
        self.shop_name_edit = QLineEdit()
        self.shop_afm_edit = QLineEdit()
        self.shop_phone_edit = QLineEdit()
        self.shop_addr_edit = QLineEdit()
        self.smtp_host_edit = QLineEdit()
        self.smtp_port_spin = QSpinBox()
        self.smtp_port_spin.setRange(1, 65535)
        self.smtp_user_edit = QLineEdit()

        s_form.addRow("<b>Ωριαία Χρέωση Εργασίας:*</b>", self.rate_spin)
        s_form.addRow("Επωνυμία Συνεργείου:", self.shop_name_edit)
        s_form.addRow("ΑΦΜ Συνεργείου:", self.shop_afm_edit)
        s_form.addRow("Τηλέφωνο:", self.shop_phone_edit)
        s_form.addRow("Διεύθυνση:", self.shop_addr_edit)
        s_form.addRow("SMTP Host (Mock):", self.smtp_host_edit)
        s_form.addRow("SMTP Port:", self.smtp_port_spin)
        s_form.addRow("E-mail Αποστολέα:", self.smtp_user_edit)
        sl.addLayout(s_form)

        note = QLabel("Σημείωση: Η αλλαγή ωριαίας χρέωσης ισχύει για τα εκκρεμή και μελλοντικά δελτία εργασίας — δεν μεταβάλλει ήδη κλειστά δελτία.")
        note.setStyleSheet("color: #52606D; font-size: 9pt; padding: 6px 0;")
        note.setWordWrap(True)
        sl.addWidget(note)

        save_s_btn = QPushButton("Αποθήκευση Ρυθμίσεων")
        save_s_btn.setProperty("class", "primaryBtn")
        save_s_btn.clicked.connect(self._save_settings)
        sl.addWidget(save_s_btn, alignment=Qt.AlignmentFlag.AlignLeft)
        sl.addStretch()
        tabs.addTab(tab_shop, "Ωριαία Χρέωση & Ρυθμίσεις")

        # Tab 2: Χρήστες
        tab_users = QWidget()
        ul = QVBoxLayout(tab_users)
        u_top = QHBoxLayout()
        self.u_search = QLineEdit()
        self.u_search.setPlaceholderText("Αναζήτηση χρήστη...")
        self.u_search.textChanged.connect(self._refresh_users)
        u_new_btn = QPushButton("+ Νέος Χρήστης")
        u_new_btn.clicked.connect(self._clear_user_form)
        u_top.addWidget(self.u_search)
        u_top.addWidget(u_new_btn)
        ul.addLayout(u_top)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        self.u_table = _make_readonly_table(["ID", "Ονοματεπώνυμο", "Username", "Ρόλος", "Κατάσταση", "Τελ. Σύνδεση"])
        self.u_table.itemSelectionChanged.connect(self._on_select_user)
        splitter.addWidget(self.u_table)

        u_grp = QGroupBox("Στοιχεία Λογαριασμού")
        uf = QFormLayout(u_grp)
        self.u_name = QLineEdit()
        self.u_username = QLineEdit()
        self.u_username.setPlaceholderText("8–25 χαρακτήρες")
        self.u_password = QLineEdit()
        self.u_password.setEchoMode(QLineEdit.EchoMode.Password)
        self.u_password.setPlaceholderText("8–25 χαρ. (κενό = χωρίς αλλαγή)")
        self.u_role = QComboBox()
        for r_val, r_lbl in ROLE_LABELS.items():
            self.u_role.addItem(r_lbl, r_val)
        self.u_active = QCheckBox("Ενεργός λογαριασμός")
        self.u_active.setChecked(True)
        uf.addRow("Ονοματεπώνυμο:*", self.u_name)
        uf.addRow("Username:*", self.u_username)
        uf.addRow("Κωδικός:*", self.u_password)
        uf.addRow("Ρόλος:*", self.u_role)
        uf.addRow("Κατάσταση:", self.u_active)

        u_save_btn = QPushButton("Αποθήκευση Χρήστη")
        u_save_btn.setProperty("class", "primaryBtn")
        u_save_btn.clicked.connect(self._save_user)
        uf.addRow(u_save_btn)
        splitter.addWidget(u_grp)
        splitter.setSizes([560, 340])
        ul.addWidget(splitter, 1)
        tabs.addTab(tab_users, "Λογαριασμοί Χρηστών")

        layout.addWidget(tabs, 1)
        self.refresh()

    def refresh(self) -> None:
        s = get_settings()
        self.rate_spin.setValue(float(s.hourly_rate))
        self.shop_name_edit.setText(s.shop_name)
        self.shop_afm_edit.setText(s.afm)
        self.shop_phone_edit.setText(s.phone)
        self.shop_addr_edit.setText(s.address)
        self.smtp_host_edit.setText(s.smtp_host)
        self.smtp_port_spin.setValue(s.smtp_port)
        self.smtp_user_edit.setText(s.smtp_user)
        self._refresh_users()

    def _save_settings(self) -> None:
        try:
            s = update_settings(
                self.current_user,
                Decimal(f"{self.rate_spin.value():.2f}"),
                shop_name=self.shop_name_edit.text(),
                phone=self.shop_phone_edit.text(),
                address=self.shop_addr_edit.text(),
                afm=self.shop_afm_edit.text(),
                smtp_host=self.smtp_host_edit.text(),
                smtp_port=self.smtp_port_spin.value(),
                smtp_user=self.smtp_user_edit.text(),
            )
            self.on_settings_updated(s)
            QMessageBox.information(self, "Επιτυχία", f"Οι ρυθμίσεις αποθηκεύτηκαν. Νέα ωριαία χρέωση: {fmt_eur(s.hourly_rate)}")
        except Exception as exc:
            QMessageBox.warning(self, "Σφάλμα", str(exc))

    def _refresh_users(self) -> None:
        users = list_users(self.current_user, self.u_search.text())
        self.u_table.setRowCount(len(users))
        for i, u in enumerate(users):
            it = QTableWidgetItem(str(u.id))
            it.setData(Qt.ItemDataRole.UserRole, (u.id, u.full_name, u.username, u.role, u.active))
            self.u_table.setItem(i, 0, it)
            self.u_table.setItem(i, 1, QTableWidgetItem(u.full_name))
            self.u_table.setItem(i, 2, QTableWidgetItem(u.username))
            self.u_table.setItem(i, 3, QTableWidgetItem(u.role_label))
            st_it = QTableWidgetItem("Ενεργός" if u.active else "Ανενεργός")
            st_it.setForeground(QColor("#166534") if u.active else QColor("#DC2626"))
            self.u_table.setItem(i, 4, st_it)
            ll = u.last_login.strftime("%d/%m/%Y %H:%M") if u.last_login else "—"
            self.u_table.setItem(i, 5, QTableWidgetItem(ll))
        self.u_table.resizeColumnsToContents()
        self.u_table.horizontalHeader().setStretchLastSection(True)

    def _on_select_user(self) -> None:
        row = self.u_table.currentRow()
        if row < 0:
            return
        uid, fname, uname, role, active = self.u_table.item(row, 0).data(Qt.ItemDataRole.UserRole)
        self.selected_user_id = uid
        self.u_name.setText(fname)
        self.u_username.setText(uname)
        self.u_password.clear()
        idx = self.u_role.findData(role)
        if idx >= 0:
            self.u_role.setCurrentIndex(idx)
        self.u_active.setChecked(bool(active))

    def _clear_user_form(self) -> None:
        self.selected_user_id = None
        self.u_table.clearSelection()
        self.u_name.clear()
        self.u_username.clear()
        self.u_password.clear()
        self.u_role.setCurrentIndex(2)
        self.u_active.setChecked(True)

    def _save_user(self) -> None:
        try:
            if self.selected_user_id is None:
                u = create_user(
                    self.current_user, self.u_name.text(), self.u_username.text(),
                    self.u_password.text(), self.u_role.currentData(), self.u_active.isChecked(),
                )
                msg = f"Ο λογαριασμός «{u.username}» δημιουργήθηκε."
            else:
                u = update_user(
                    self.current_user, self.selected_user_id, self.u_name.text(),
                    self.u_username.text(), self.u_role.currentData(), self.u_active.isChecked(),
                    new_password=self.u_password.text() or None,
                )
                msg = f"Ο λογαριασμός «{u.username}» ενημερώθηκε."
            self._refresh_users()
            QMessageBox.information(self, "Επιτυχία", msg)
        except Exception as exc:
            QMessageBox.warning(self, "Σφάλμα", str(exc))


# ==============================================================================
# ΚΥΡΙΩΣ ΠΑΡΑΘΥΡΟ ΜΕ SIDEBAR & QStackedWidget (ΟΘ-02 έως ΟΘ-09)
# ==============================================================================
class MainWindow(QMainWindow):
    def __init__(self, current_user: User, on_logout):
        super().__init__()
        self.current_user = current_user
        self.on_logout = on_logout
        self.setWindowTitle(f"M&M Auto Service — {current_user.role_label}")
        self.resize(1280, 780)
        self.setMinimumSize(1024, 660)

        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # Sidebar
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sl = QVBoxLayout(sidebar)
        sl.setContentsMargins(12, 16, 12, 14)
        sl.setSpacing(6)

        title = QLabel("🔧 M&M Auto")
        title.setObjectName("sidebarTitle")
        sub = QLabel("Διαχείριση Συνεργείου DEMO")
        sub.setObjectName("sidebarSubtitle")
        sl.addWidget(title)
        sl.addWidget(sub)
        sl.addSpacing(6)

        user_card = QFrame()
        user_card.setObjectName("sidebarUserCard")
        ucl = QVBoxLayout(user_card)
        ucl.setContentsMargins(8, 6, 8, 6)
        ucl.setSpacing(2)
        u_name = QLabel(current_user.full_name)
        u_name.setObjectName("sidebarUserName")
        u_role = QLabel(f"Ρόλος: {current_user.role_label}")
        u_role.setObjectName("sidebarUserRole")
        ucl.addWidget(u_name)
        ucl.addWidget(u_role)
        sl.addWidget(user_card)
        sl.addSpacing(10)

        self.nav_buttons: dict[str, QPushButton] = {}
        self.stack = QStackedWidget()
        self.pages: dict[str, QWidget] = {}

        role = current_user.role
        # (key, label, allowed_roles, factory)
        nav_defs = [
            ("dashboard", "🏠  ΟΘ-02 Κεντρικό Μενού", {Role.OWNER.value, Role.RECEPTION.value, Role.MECHANIC.value}),
            ("customers", "👤  ΟΘ-03 Πελάτες", {Role.OWNER.value, Role.RECEPTION.value}),
            ("vehicles", "🚗  ΟΘ-04 Οχήματα", {Role.OWNER.value, Role.RECEPTION.value, Role.MECHANIC.value}),
            ("workorders", "📋  ΟΘ-05 Δελτία Εργασίας", {Role.OWNER.value, Role.RECEPTION.value, Role.MECHANIC.value}),
            ("templates", "🗂  ΟΘ-06 Πρότυπα Service", {Role.OWNER.value, Role.RECEPTION.value, Role.MECHANIC.value}),
            ("parts", "🔩  ΟΘ-07 Ανταλλακτικά / CSV", {Role.OWNER.value, Role.RECEPTION.value, Role.MECHANIC.value}),
            ("search", "🔍  ΟΘ-08 Αναζήτηση", {Role.OWNER.value, Role.RECEPTION.value, Role.MECHANIC.value}),
            ("settings", "⚙  ΟΘ-09 Χρήστες & Ρυθμίσεις", {Role.OWNER.value}),
        ]

        # Build pages (only build allowed pages so restricted screens can't even be bypassed)
        self.pages["dashboard"] = DashboardPage(current_user, self.navigate)
        if role in (Role.OWNER.value, Role.RECEPTION.value):
            self.pages["customers"] = CustomersPage(current_user, self.navigate)
        self.pages["vehicles"] = VehiclesPage(current_user, self.navigate)
        self.pages["workorders"] = WorkOrdersPage(current_user)
        self.pages["templates"] = TemplatesPage(current_user, self.navigate)
        self.pages["parts"] = SparePartsPage(current_user)
        self.pages["search"] = SearchPage(current_user, self.navigate)
        if role == Role.OWNER.value:
            self.pages["settings"] = SettingsPage(current_user, self._update_status_bar)

        for key, page in self.pages.items():
            self.stack.addWidget(page)

        for key, text, allowed in nav_defs:
            btn = QPushButton(text)
            btn.setProperty("class", "navBtn")
            btn.setCheckable(True)
            is_allowed = role in allowed
            btn.setEnabled(is_allowed)
            if not is_allowed:
                btn.setToolTip("Δεν έχετε δικαίωμα πρόσβασης σε αυτή την οθόνη.")
            btn.clicked.connect(lambda _=False, k=key: self.navigate(k))
            self.nav_buttons[key] = btn
            sl.addWidget(btn)

        sl.addStretch()
        logout_btn = QPushButton("↩  Αποσύνδεση")
        logout_btn.setProperty("class", "navBtn")
        logout_btn.clicked.connect(self.on_logout)
        sl.addWidget(logout_btn)

        main_layout.addWidget(sidebar)
        main_layout.addWidget(self.stack, 1)

        self._update_status_bar()
        self.navigate("dashboard")

    def _update_status_bar(self, settings=None) -> None:
        s = settings or get_settings()
        self.statusBar().showMessage(
            f"Χρήστης: {self.current_user.username} ({self.current_user.role_label})  |  "
            f"Ωριαία Χρέωση: {fmt_eur(s.hourly_rate)} (χωρίς ΦΠΑ)  |  "
            f"ΦΠΑ: 24%  |  Βάση: {DB_PATH.name} (SQLite)"
        )

    def navigate(self, key: str, params: dict | None = None) -> None:
        if key not in self.pages:
            QMessageBox.warning(self, "Περιορισμένη Πρόσβαση", "Δεν έχετε δικαίωμα πρόσβασης σε αυτή την οθόνη.")
            return
        params = params or {}
        for k, b in self.nav_buttons.items():
            b.setChecked(k == key)
        page = self.pages[key]
        self.stack.setCurrentWidget(page)

        if hasattr(page, "refresh"):
            page.refresh()

        if key == "vehicles":
            if params.get("action") == "new":
                page.start_new_vehicle(params.get("customer_id"))
            elif "vehicle_id" in params:
                page.select_vehicle_by_id(params["vehicle_id"])
        elif key == "workorders":
            if params.get("action") == "new":
                page.open_new_dialog(params.get("vehicle_id"))
            elif "work_order_id" in params:
                page.select_work_order_by_id(params["work_order_id"])
