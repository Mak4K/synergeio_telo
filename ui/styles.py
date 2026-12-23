"""Μοντέρνο και καθαρό ελληνικό θέμα διεπαφής PySide6 (Qt 6)."""

APP_QSS = """
QWidget {
    font-family: "Segoe UI", "Arial", sans-serif;
    font-size: 10pt;
    color: #1F2933;
}

QMainWindow, QDialog {
    background-color: #F4F6F9;
}

/* Sidebar */
#sidebar {
    background-color: #1B3352;
    min-width: 228px;
    max-width: 228px;
}

#sidebarTitle {
    color: #FFFFFF;
    font-size: 13pt;
    font-weight: 700;
    padding: 4px 0;
}

#sidebarSubtitle {
    color: #B0C4DE;
    font-size: 8.5pt;
}

#sidebarUserCard {
    background-color: #244268;
    border-radius: 8px;
    padding: 8px;
}

#sidebarUserName {
    color: #FFFFFF;
    font-weight: 600;
    font-size: 9.5pt;
}

#sidebarUserRole {
    color: #93C5FD;
    font-size: 8.5pt;
}

QPushButton.navBtn {
    background-color: transparent;
    color: #E2E8F0;
    text-align: left;
    padding: 9px 14px;
    border: none;
    border-radius: 6px;
    font-size: 9.5pt;
    font-weight: 500;
}

QPushButton.navBtn:hover {
    background-color: #284A73;
    color: #FFFFFF;
}

QPushButton.navBtn:checked {
    background-color: #2563EB;
    color: #FFFFFF;
    font-weight: 600;
}

QPushButton.navBtn:disabled {
    color: #64748B;
}

/* Cards / GroupBoxes */
QGroupBox {
    background-color: #FFFFFF;
    border: 1px solid #D9E2EC;
    border-radius: 8px;
    margin-top: 10px;
    padding: 12px 10px 10px 10px;
    font-weight: 600;
    color: #1B3352;
}

QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 12px;
    padding: 0 6px;
    background-color: #FFFFFF;
}

QFrame.card {
    background-color: #FFFFFF;
    border: 1px solid #D9E2EC;
    border-radius: 10px;
}

QFrame.statCard {
    background-color: #FFFFFF;
    border: 1px solid #D9E2EC;
    border-left: 4px solid #2563EB;
    border-radius: 8px;
    padding: 8px;
}

QLabel.pageTitle {
    font-size: 16pt;
    font-weight: 700;
    color: #1B3352;
}

QLabel.pageSubtitle {
    font-size: 9.5pt;
    color: #52606D;
}

QLabel.statValue {
    font-size: 19pt;
    font-weight: 700;
    color: #1B3352;
}

QLabel.statLabel {
    font-size: 9pt;
    color: #616E7C;
}

QLabel.badgePending {
    background-color: #FEF3C7;
    color: #92400E;
    border: 1px solid #FCD34D;
    border-radius: 4px;
    padding: 2px 8px;
    font-weight: 700;
    font-size: 9pt;
}

QLabel.badgeClosed {
    background-color: #DCFCE7;
    color: #166534;
    border: 1px solid #86EFAC;
    border-radius: 4px;
    padding: 2px 8px;
    font-weight: 700;
    font-size: 9pt;
}

/* Inputs */
QLineEdit, QTextEdit, QPlainTextEdit, QComboBox, QSpinBox, QDoubleSpinBox, QDateEdit {
    background-color: #FFFFFF;
    border: 1px solid #CBD2D9;
    border-radius: 5px;
    padding: 5px 8px;
    min-height: 22px;
}

QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus, QComboBox:focus,
QSpinBox:focus, QDoubleSpinBox:focus, QDateEdit:focus {
    border: 1.5px solid #2563EB;
}

QLineEdit:disabled, QTextEdit:disabled, QComboBox:disabled,
QSpinBox:disabled, QDoubleSpinBox:disabled, QDateEdit:disabled {
    background-color: #EDF2F7;
    color: #64748B;
}

/* Buttons */
QPushButton {
    background-color: #E4E7EB;
    color: #1F2933;
    border: 1px solid #CBD2D9;
    border-radius: 5px;
    padding: 6px 13px;
    font-weight: 600;
}

QPushButton:hover {
    background-color: #CBD2D9;
}

QPushButton:disabled {
    background-color: #F1F5F9;
    color: #94A3B8;
    border-color: #E2E8F0;
}

QPushButton.primaryBtn {
    background-color: #2563EB;
    color: #FFFFFF;
    border: 1px solid #1D4ED8;
}

QPushButton.primaryBtn:hover {
    background-color: #1D4ED8;
}

QPushButton.successBtn {
    background-color: #059669;
    color: #FFFFFF;
    border: 1px solid #047857;
}

QPushButton.successBtn:hover {
    background-color: #047857;
}

QPushButton.dangerBtn {
    background-color: #DC2626;
    color: #FFFFFF;
    border: 1px solid #B91C1C;
}

QPushButton.dangerBtn:hover {
    background-color: #B91C1C;
}

QPushButton.warningBtn {
    background-color: #D97706;
    color: #FFFFFF;
    border: 1px solid #B45309;
}

QPushButton.warningBtn:hover {
    background-color: #B45309;
}

/* Tables */
QTableWidget {
    background-color: #FFFFFF;
    alternate-background-color: #F8FAFC;
    border: 1px solid #D9E2EC;
    border-radius: 6px;
    gridline-color: #E4E7EB;
    selection-background-color: #DBEAFE;
    selection-color: #1E3A5F;
}

QHeaderView::section {
    background-color: #1B3352;
    color: #FFFFFF;
    padding: 6px 8px;
    border: none;
    border-right: 1px solid #284A73;
    font-weight: 600;
    font-size: 9pt;
}

QTabWidget::pane {
    border: 1px solid #D9E2EC;
    background-color: #FFFFFF;
    border-radius: 6px;
}

QTabBar::tab {
    background-color: #E4E7EB;
    color: #3E4C59;
    padding: 7px 14px;
    border-top-left-radius: 5px;
    border-top-right-radius: 5px;
    margin-right: 2px;
    font-weight: 600;
}

QTabBar::tab:selected {
    background-color: #FFFFFF;
    color: #1B3352;
    border: 1px solid #D9E2EC;
    border-bottom: none;
}

QStatusBar {
    background-color: #FFFFFF;
    border-top: 1px solid #D9E2EC;
    color: #52606D;
}
"""
