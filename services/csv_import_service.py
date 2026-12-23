"""Υπηρεσία μαζικής εισαγωγής/ενημέρωσης ανταλλακτικών από UTF-8 CSV (Π7.2, UC-10)."""
from __future__ import annotations

import csv
import unicodedata
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from pathlib import Path

from sqlalchemy import select

from database import SessionLocal
from models import Role, SparePart, User, round_money
from .auth_service import require_role


@dataclass
class ImportReport:
    inserted: int = 0
    updated: int = 0
    rejected_rows: list[tuple[int, str]] = field(default_factory=list)
    total_rows: int = 0


def _norm_header(name: str) -> str:
    """Κανονικοποιεί όνομα στήλης (πεζά, χωρίς τόνους/κενά)."""
    txt = (name or "").strip().lower().replace("\ufeff", "")
    nfkd = unicodedata.normalize("NFKD", txt)
    no_accents = "".join(ch for ch in nfkd if not unicodedata.combining(ch))
    return no_accents.replace(" ", "_").replace("-", "_")


HEADER_ALIASES = {
    "code": {"code", "sku", "κωδικος", "κωδικος_ανταλλακτικου"},
    "description": {"description", "desc", "περιγραφη"},
    "manufacturer": {"manufacturer", "brand", "κατασκευαστης"},
    "compatible_models": {"compatible_models", "compatible", "models", "συμβατα_μοντελα", "συμβατα"},
    "unit_price": {"unit_price", "price", "τιμη", "τιμη_μοναδας"},
}


def _map_columns(raw_headers: list[str]) -> dict[str, str]:
    normalized = {_norm_header(h): h for h in raw_headers}
    mapping: dict[str, str] = {}
    for canonical, aliases in HEADER_ALIASES.items():
        for alias in aliases:
            if alias in normalized:
                mapping[canonical] = normalized[alias]
                break
    required = {"code", "description", "manufacturer", "unit_price"}
    missing = required - set(mapping.keys())
    if missing:
        raise ValueError(
            "Λείπουν απαιτούμενες στήλες στο CSV. Απαιτούνται: "
            "κωδικός, περιγραφή, κατασκευαστής, συμβατά μοντέλα, τιμή "
            "(ή code, description, manufacturer, compatible_models, unit_price)."
        )
    return mapping


def _parse_price(raw: str) -> Decimal:
    txt = (raw or "").strip().replace("€", "").replace(" ", "")
    if not txt:
        raise ValueError("Κενή τιμή.")
    if "," in txt and "." in txt:
        if txt.rfind(",") > txt.rfind("."):
            txt = txt.replace(".", "").replace(",", ".")
        else:
            txt = txt.replace(",", "")
    else:
        txt = txt.replace(",", ".")
    try:
        d = round_money(Decimal(txt))
    except (InvalidOperation, ValueError):
        raise ValueError(f"Μη έγκυρη τιμή «{raw}».")
    if d <= Decimal("0.00"):
        raise ValueError(f"Η τιμή πρέπει να είναι > 0,00 € (δόθηκε {d:.2f} €).")
    return d


def import_spare_parts_csv(current_user: User, file_path: str | Path) -> ImportReport:
    """Εισαγωγή/ενημέρωση (upsert) καταλόγου ανταλλακτικών από UTF-8 CSV."""
    require_role(current_user, (Role.OWNER.value, Role.RECEPTION.value))
    path = Path(file_path)
    if not path.exists() or not path.is_file():
        raise ValueError("Το αρχείο CSV δεν βρέθηκε.")

    try:
        content = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        raise ValueError("Μη έγκυρη κωδικοποίηση αρχείου. Το CSV πρέπει να είναι σε UTF-8.")

    lines = content.splitlines()
    if not lines:
        raise ValueError("Το αρχείο CSV είναι κενό.")
    if len(lines) > 50_001:
        raise ValueError("Το αρχείο CSV υπερβαίνει το όριο των 50.000 γραμμών.")

    first_line = lines[0]
    delimiter = ";" if first_line.count(";") > first_line.count(",") else ","

    reader = csv.DictReader(lines, delimiter=delimiter)
    if not reader.fieldnames:
        raise ValueError("Δεν βρέθηκε γραμμή κεφαλίδων στο αρχείο CSV.")
    col_map = _map_columns(list(reader.fieldnames))

    report = ImportReport()
    with SessionLocal() as session:
        existing_map = {
            p.code: p for p in session.scalars(select(SparePart)).all()
        }

        for row_idx, row in enumerate(reader, start=2):
            report.total_rows += 1
            try:
                code = (row.get(col_map["code"]) or "").strip().upper()
                desc = (row.get(col_map["description"]) or "").strip()
                mfg = (row.get(col_map["manufacturer"]) or "").strip()
                compat = (
                    (row.get(col_map["compatible_models"]) or "").strip()
                    if "compatible_models" in col_map
                    else ""
                )
                price_raw = row.get(col_map["unit_price"]) or ""

                if not (2 <= len(code) <= 40):
                    raise ValueError("Κωδικός κενός ή εκτός ορίων (2–40 χαρ.).")
                if not (3 <= len(desc) <= 150):
                    raise ValueError("Περιγραφή κενή ή εκτός ορίων (3–150 χαρ.).")
                if not (2 <= len(mfg) <= 60):
                    raise ValueError("Κατασκευαστής κενός ή εκτός ορίων (2–60 χαρ.).")
                if len(compat) > 250:
                    compat = compat[:250]
                price = _parse_price(price_raw)

                existing = existing_map.get(code)
                if existing is not None:
                    existing.description = desc
                    existing.manufacturer = mfg
                    existing.compatible_models = compat
                    existing.unit_price = price
                    report.updated += 1
                else:
                    new_part = SparePart(
                        code=code,
                        description=desc,
                        manufacturer=mfg,
                        compatible_models=compat,
                        unit_price=price,
                    )
                    session.add(new_part)
                    existing_map[code] = new_part
                    report.inserted += 1
            except ValueError as exc:
                report.rejected_rows.append((row_idx, str(exc)))

        session.commit()

    return report
