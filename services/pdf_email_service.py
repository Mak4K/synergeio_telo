"""Υπηρεσία παραγωγής ελληνικών A4 PDF (ReportLab) και προσομοίωσης αποστολής e-mail (Π9.1, Π9.2)."""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from pathlib import Path
from xml.sax.saxutils import escape as xml_escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from database import EXPORTS_DIR, SessionLocal, ensure_directories
from models import Role, User, WorkOrder, round_money
from .auth_service import get_settings, require_role
from .customer_vehicle_service import (
    get_customer,
    get_odometer_history,
    get_vehicle,
    is_valid_email,
)
from .workorder_service import get_work_order

_FONT_REGISTERED = False
FONT_REGULAR = "GreekFont"
FONT_BOLD = "GreekFontBold"


def _register_greek_fonts() -> None:
    """Ενσωματώνει γραμματοσειρά Unicode με πλήρη ελληνικά (DejaVuSans / Arial)."""
    global _FONT_REGISTERED
    if _FONT_REGISTERED:
        return

    candidates = [
        (Path(r"C:\Windows\Fonts\arial.ttf"), Path(r"C:\Windows\Fonts\arialbd.ttf")),
        (Path(r"C:\Windows\Fonts\segoeui.ttf"), Path(r"C:\Windows\Fonts\segoeuib.ttf")),
        (Path(r"C:\Windows\Fonts\tahoma.ttf"), Path(r"C:\Windows\Fonts\tahomabd.ttf")),
        (Path(r"C:\Windows\Fonts\calibri.ttf"), Path(r"C:\Windows\Fonts\calibrib.ttf")),
    ]
    # Προτεραιότητα σε DejaVuSans (π.χ. από φάκελο fonts/ ή matplotlib)
    local_reg = Path(__file__).resolve().parent.parent / "fonts" / "DejaVuSans.ttf"
    local_bold = Path(__file__).resolve().parent.parent / "fonts" / "DejaVuSans-Bold.ttf"
    if local_reg.exists() and local_bold.exists():
        candidates.insert(0, (local_reg, local_bold))

    try:
        import matplotlib  # noqa: PLC0415
        ttf_dir = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
        dj_reg = ttf_dir / "DejaVuSans.ttf"
        dj_bold = ttf_dir / "DejaVuSans-Bold.ttf"
        if dj_reg.exists() and dj_bold.exists():
            candidates.insert(0, (dj_reg, dj_bold))
    except Exception:
        pass

    for reg_path, bold_path in candidates:
        if reg_path.exists():
            pdfmetrics.registerFont(TTFont(FONT_REGULAR, str(reg_path)))
            pdfmetrics.registerFont(TTFont(FONT_BOLD, str(bold_path if bold_path.exists() else reg_path)))
            pdfmetrics.registerFontFamily(
                FONT_REGULAR,
                normal=FONT_REGULAR,
                bold=FONT_BOLD,
                italic=FONT_REGULAR,
                boldItalic=FONT_BOLD,
            )
            _FONT_REGISTERED = True
            return

    raise RuntimeError("Δεν βρέθηκε γραμματοσειρά Unicode για ελληνικό PDF.")


def _fmt_eur(val: Decimal | None) -> str:
    if val is None:
        return "—"
    return f"{round_money(val):.2f} €".replace(".", ",")


def _fmt_date(d) -> str:
    return d.strftime("%d/%m/%Y") if d else "—"


def _styles():
    _register_greek_fonts()
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle("GTitle", parent=base["Heading1"], fontName=FONT_BOLD, fontSize=16, textColor=colors.HexColor("#1E3A5F"), spaceAfter=4),
        "subtitle": ParagraphStyle("GSub", parent=base["Normal"], fontName=FONT_REGULAR, fontSize=9, textColor=colors.HexColor("#52606D"), spaceAfter=10),
        "section": ParagraphStyle("GSec", parent=base["Heading2"], fontName=FONT_BOLD, fontSize=11, textColor=colors.HexColor("#1E3A5F"), spaceBefore=10, spaceAfter=4),
        "body": ParagraphStyle("GBody", parent=base["Normal"], fontName=FONT_REGULAR, fontSize=9.5, leading=13, textColor=colors.HexColor("#1F2933")),
        "small": ParagraphStyle("GSmall", parent=base["Normal"], fontName=FONT_REGULAR, fontSize=8, textColor=colors.HexColor("#616E7C")),
    }


def _header_elements(st, doc_title: str) -> list:
    settings = get_settings()
    now_str = datetime.now().strftime("%d/%m/%Y %H:%M")
    return [
        Paragraph(xml_escape(settings.shop_name), st["title"]),
        Paragraph(
            xml_escape(
                f"ΑΦΜ: {settings.afm} | Διεύθυνση: {settings.address} | Τηλ: {settings.phone} | E-mail: {settings.smtp_user}"
            ),
            st["subtitle"],
        ),
        Paragraph(f"<b>{xml_escape(doc_title)}</b> &nbsp;&nbsp; (Ημ/νία έκδοσης: {now_str})", st["section"]),
        Spacer(1, 0.2 * cm),
    ]


def _styled_table(data, col_widths, header_row: bool = True, align_right_cols: set[int] | None = None):
    tbl = Table(data, colWidths=col_widths, repeatRows=1 if header_row else 0)
    cmds = [
        ("FONTNAME", (0, 0), (-1, -1), FONT_REGULAR),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD2D9")),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]
    if header_row:
        cmds += [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A5F")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), FONT_BOLD),
        ]
        for r in range(1, len(data)):
            if r % 2 == 0:
                cmds.append(("BACKGROUND", (0, r), (-1, r), colors.HexColor("#F5F7FA")))
    for col in (align_right_cols or set()):
        cmds.append(("ALIGN", (col, 0), (col, -1), "RIGHT"))
    tbl.setStyle(TableStyle(cmds))
    return tbl


def generate_work_order_pdf(work_order_id: int, output_path: Path | None = None) -> Path:
    wo = get_work_order(work_order_id)
    if wo is None:
        raise ValueError("Το δελτίο εργασίας δεν βρέθηκε.")

    ensure_directories()
    st = _styles()
    out = Path(output_path) if output_path else EXPORTS_DIR / f"deltio_{wo.id}_{wo.vehicle.plate_number}.pdf"

    doc = SimpleDocTemplate(
        str(out),
        pagesize=A4,
        leftMargin=1.5 * cm,
        rightMargin=1.5 * cm,
        topMargin=1.5 * cm,
        bottomMargin=1.5 * cm,
        title=f"Δελτίο Εργασίας #{wo.id}",
    )

    elements = _header_elements(st, f"Δελτίο Εργασίας #{wo.id} — {wo.status_label}")
    v = wo.vehicle
    c = v.customer

    info_data = [
        ["Πελάτης", c.full_name, "Αρ. Κυκλοφορίας", v.plate_number],
        ["ΑΦΜ Πελάτη", c.afm, "VIN", v.vin],
        ["Τηλέφωνο", c.phone, "Μάρκα / Μοντέλο", f"{v.brand} {v.model}"],
        ["E-mail", c.email or "—", "Καύσιμο / Κυβισμός", f"{v.fuel_type} / {v.engine_cc} cm³"],
        ["Ημ/νία Εισόδου", _fmt_date(wo.entry_date), "Χιλιόμετρα", f"{wo.odometer_km:,} km".replace(",", ".")],
        ["Ημ/νία Εξόδου", _fmt_date(wo.exit_date), "Μηχανικός", wo.mechanic.full_name if wo.mechanic else "—"],
        ["Παραστατικό", f"{wo.receipt_type} {wo.receipt_number}".strip() or "—", "Κατάσταση", wo.status_label],
    ]
    info_tbl = Table(info_data, colWidths=[3.3 * cm, 5.7 * cm, 3.8 * cm, 5.2 * cm])
    info_tbl.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), FONT_REGULAR),
        ("FONTNAME", (0, 0), (0, -1), FONT_BOLD),
        ("FONTNAME", (2, 0), (2, -1), FONT_BOLD),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#E4E7EB")),
        ("BACKGROUND", (2, 0), (2, -1), colors.HexColor("#E4E7EB")),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD2D9")),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    elements.append(info_tbl)

    if wo.odometer_justification:
        elements.append(Spacer(1, 0.2 * cm))
        elements.append(Paragraph(f"<b>Αιτιολόγηση μειωμένης ένδειξης χιλιομετρητή:</b> {xml_escape(wo.odometer_justification)}", st["body"]))

    elements.append(Paragraph("Περιγραφή Βλάβης Πελάτη", st["section"]))
    elements.append(Paragraph(xml_escape(wo.complaint or "—").replace("\n", "<br/>"), st["body"]))

    elements.append(Paragraph("Διάγνωση", st["section"]))
    elements.append(Paragraph(xml_escape(wo.diagnosis or "—").replace("\n", "<br/>"), st["body"]))

    elements.append(Paragraph("Εκτελεσθείσες Εργασίες", st["section"]))
    elements.append(Paragraph(xml_escape(wo.tasks or "—").replace("\n", "<br/>"), st["body"]))

    elements.append(Paragraph("Ανταλλακτικά", st["section"]))
    if wo.parts:
        parts_data = [["Κωδικός", "Περιγραφή", "Ποσ.", "Τιμή (χωρίς ΦΠΑ)", "Σύνολο"]]
        for wp in wo.parts:
            parts_data.append([
                wp.spare_part.code,
                wp.spare_part.description,
                str(wp.quantity),
                _fmt_eur(wp.unit_price_snapshot),
                _fmt_eur(wp.line_total()),
            ])
        elements.append(_styled_table(
            parts_data,
            [2.8 * cm, 7.6 * cm, 1.6 * cm, 3.5 * cm, 2.5 * cm],
            align_right_cols={2, 3, 4},
        ))
    else:
        elements.append(Paragraph("Δεν καταχωρίστηκαν ανταλλακτικά.", st["body"]))

    # Σύνοψη Κόστους & ΦΠΑ 24%
    elements.append(Spacer(1, 0.4 * cm))
    net, vat, grand = wo.calculate_totals(get_settings().vat_rate)
    labor_sub = wo.labor_subtotal()
    parts_sub = wo.parts_subtotal()
    totals_data = [
        ["Κόστος Εργασίας", f"{wo.labor_hours:.2f} ώρες × {_fmt_eur(wo.applied_hourly_rate)}".replace(".", ","), _fmt_eur(labor_sub)],
        ["Κόστος Ανταλλακτικών", "", _fmt_eur(parts_sub)],
        ["Καθαρή Αξία", "", _fmt_eur(net)],
        ["ΦΠΑ 24%", "", _fmt_eur(vat)],
        ["ΤΕΛΙΚΟ ΣΥΝΟΛΟ", "", _fmt_eur(grand)],
    ]
    totals_tbl = Table(totals_data, colWidths=[6.0 * cm, 8.0 * cm, 4.0 * cm])
    totals_tbl.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), FONT_REGULAR),
        ("FONTNAME", (0, -1), (-1, -1), FONT_BOLD),
        ("FONTSIZE", (0, 0), (-1, -2), 9),
        ("FONTSIZE", (0, -1), (-1, -1), 11),
        ("ALIGN", (2, 0), (2, -1), "RIGHT"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD2D9")),
        ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#1E3A5F")),
        ("TEXTCOLOR", (0, -1), (-1, -1), colors.white),
        ("BACKGROUND", (0, 2), (-1, 3), colors.HexColor("#F5F7FA")),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    elements.append(totals_tbl)

    if wo.photos:
        elements.append(Spacer(1, 0.3 * cm))
        elements.append(Paragraph(f"Συνημμένες Φωτογραφίες: {len(wo.photos)}", st["small"]))

    elements.append(Spacer(1, 0.6 * cm))
    elements.append(Paragraph("Παραγωγή εγγράφου από το Σύστημα Διαχείρισης Συνεργείου (DEMO έκδοση).", st["small"]))

    doc.build(elements)
    return out


def generate_customer_pdf(customer_id: int, output_path: Path | None = None) -> Path:
    c = get_customer(customer_id)
    if c is None:
        raise ValueError("Ο πελάτης δεν βρέθηκε.")
    ensure_directories()
    st = _styles()
    out = Path(output_path) if output_path else EXPORTS_DIR / f"pelatis_{c.id}_{c.afm}.pdf"

    doc = SimpleDocTemplate(str(out), pagesize=A4, leftMargin=1.5 * cm, rightMargin=1.5 * cm, topMargin=1.5 * cm, bottomMargin=1.5 * cm)
    elements = _header_elements(st, f"Καρτέλα Πελάτη #{c.id}")
    data = [
        ["Ονοματεπώνυμο / Επωνυμία", c.full_name],
        ["ΑΦΜ", c.afm],
        ["Τηλέφωνο", c.phone],
        ["E-mail", c.email or "—"],
        ["Διεύθυνση", c.address],
    ]
    elements.append(_styled_table(data, [5.5 * cm, 12.5 * cm], header_row=False))
    elements.append(Paragraph("Οχήματα Πελάτη", st["section"]))
    if c.vehicles:
        vdata = [["Αρ. Κυκλοφορίας", "VIN", "Μάρκα / Μοντέλο", "Καύσιμο", "Κυβισμός", "1η Άδεια"]]
        for v in c.vehicles:
            vdata.append([v.plate_number, v.vin, f"{v.brand} {v.model}", v.fuel_type, f"{v.engine_cc} cm³", _fmt_date(v.first_reg_date)])
        elements.append(_styled_table(vdata, [2.7 * cm, 4.0 * cm, 4.4 * cm, 2.5 * cm, 2.1 * cm, 2.3 * cm]))
    else:
        elements.append(Paragraph("Δεν υπάρχουν καταχωρισμένα οχήματα.", st["body"]))
    doc.build(elements)
    return out


def generate_vehicle_pdf(vehicle_id: int, output_path: Path | None = None) -> Path:
    v = get_vehicle(vehicle_id)
    if v is None:
        raise ValueError("Το όχημα δεν βρέθηκε.")
    ensure_directories()
    st = _styles()
    out = Path(output_path) if output_path else EXPORTS_DIR / f"oxima_{v.id}_{v.plate_number}.pdf"

    doc = SimpleDocTemplate(str(out), pagesize=A4, leftMargin=1.5 * cm, rightMargin=1.5 * cm, topMargin=1.5 * cm, bottomMargin=1.5 * cm)
    elements = _header_elements(st, f"Καρτέλα Οχήματος — {v.plate_number}")
    vdata = [
        ["Αρ. Κυκλοφορίας", v.plate_number, "Κάτοχος", v.customer.full_name],
        ["VIN", v.vin, "ΑΦΜ Κατόχου", v.customer.afm],
        ["Μάρκα / Μοντέλο", f"{v.brand} {v.model}", "1η Άδεια", _fmt_date(v.first_reg_date)],
        ["Καύσιμο", v.fuel_type, "Κυβισμός", f"{v.engine_cc} cm³"],
    ]
    elements.append(_styled_table(vdata, [3.3 * cm, 5.7 * cm, 3.0 * cm, 6.0 * cm], header_row=False))

    elements.append(Paragraph("Ιστορικό Χιλιομέτρων", st["section"]))
    odo = get_odometer_history(v.id)
    if odo:
        odata = [["Δελτίο", "Ημερομηνία", "Χιλιόμετρα", "Δkm", "km/μήνα", "Παρατήρηση"]]
        for r in odo:
            d_txt = f"{r['delta_km']:+,} km".replace(",", ".") if r["delta_km"] is not None else "—"
            r_txt = f"{r['km_per_month']:.1f}".replace(".", ",") if r["km_per_month"] is not None else "—"
            odata.append([f"#{r['work_order_id']}", _fmt_date(r["entry_date"]), f"{r['odometer_km']:,} km".replace(",", "."), d_txt, r_txt, r["justification"] or "—"])
        elements.append(_styled_table(odata, [1.8 * cm, 2.5 * cm, 2.7 * cm, 2.5 * cm, 2.2 * cm, 6.3 * cm]))
    else:
        elements.append(Paragraph("Δεν υπάρχει ιστορικό χιλιομέτρων.", st["body"]))

    elements.append(Paragraph("Ιστορικό Επισκέψεων (Δελτία Εργασίας)", st["section"]))
    if v.work_orders:
        wdata = [["Δελτίο", "Είσοδος", "Έξοδος", "Βλάβη", "Μηχανικός", "Κατάσταση", "Σύνολο"]]
        for wo in v.work_orders:
            wdata.append([
                f"#{wo.id}",
                _fmt_date(wo.entry_date),
                _fmt_date(wo.exit_date),
                (wo.complaint or "")[:40],
                wo.mechanic.full_name if wo.mechanic else "—",
                wo.status_label,
                _fmt_eur(wo.grand_total),
            ])
        elements.append(_styled_table(wdata, [1.6 * cm, 2.1 * cm, 2.1 * cm, 4.6 * cm, 2.9 * cm, 2.2 * cm, 2.5 * cm], align_right_cols={6}))
    else:
        elements.append(Paragraph("Δεν υπάρχουν επισκέψεις.", st["body"]))

    doc.build(elements)
    return out


def generate_search_results_pdf(rows: list[dict], criteria_summary: str = "", output_path: Path | None = None) -> Path:
    ensure_directories()
    st = _styles()
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out = Path(output_path) if output_path else EXPORTS_DIR / f"anazitisi_{stamp}.pdf"
    doc = SimpleDocTemplate(str(out), pagesize=A4, leftMargin=1.2 * cm, rightMargin=1.2 * cm, topMargin=1.5 * cm, bottomMargin=1.5 * cm)
    elements = _header_elements(st, "Αποτελέσματα Αναζήτησης")
    if criteria_summary:
        elements.append(Paragraph(f"<b>Κριτήρια:</b> {xml_escape(criteria_summary)}", st["subtitle"]))
    if rows:
        data = [["Δελτίο", "Πινακίδα", "Πελάτης", "Μάρκα/Μοντέλο", "Είσοδος", "Μηχανικός", "Κατάσταση", "Σύνολο"]]
        for r in rows:
            data.append([
                f"#{r['work_order_id']}" if r["work_order_id"] else "—",
                r["plate_number"],
                r["customer_name"][:25],
                r["brand_model"][:22],
                _fmt_date(r["entry_date"]),
                r["mechanic_name"][:18],
                r["status_label"],
                _fmt_eur(r["grand_total"]),
            ])
        elements.append(_styled_table(data, [1.6 * cm, 2.2 * cm, 3.6 * cm, 3.1 * cm, 2.1 * cm, 2.6 * cm, 1.8 * cm, 1.6 * cm], align_right_cols={7}))
    else:
        elements.append(Paragraph("Δεν βρέθηκαν αποτελέσματα.", st["body"]))
    doc.build(elements)
    return out


def send_work_order_email_mock(current_user: User, work_order_id: int) -> tuple[Path, str]:
    """Προσομοίωση αποστολής e-mail (Π9.2, ΣΕ-18):
    1. Ελέγχει έγκυρο e-mail πελάτη.
    2. Δημιουργεί A4 PDF στον φάκελο exports/.
    3. Καταγράφει ημερομηνία/ώρα αποστολής στο δελτίο.
    4. Επιστρέφει μήνυμα επιβεβαίωσης «Εστάλη στον πελάτη».
    """
    require_role(current_user, (Role.OWNER.value, Role.RECEPTION.value))
    wo = get_work_order(work_order_id)
    if wo is None:
        raise ValueError("Το δελτίο εργασίας δεν βρέθηκε.")

    customer_email = (wo.vehicle.customer.email or "").strip()
    if not customer_email or not is_valid_email(customer_email):
        raise ValueError("Δεν υπάρχει έγκυρο e-mail πελάτη για αποστολή.")

    pdf_path = generate_work_order_pdf(work_order_id)

    with SessionLocal() as session:
        wo_db = session.get(WorkOrder, work_order_id)
        if wo_db:
            wo_db.email_sent_at = datetime.now()
            wo_db.email_sent_to = customer_email
            session.commit()

    return pdf_path, f"Εστάλη στον πελάτη ({customer_email}).\nΤο PDF αποθηκεύτηκε στο: {pdf_path}"
