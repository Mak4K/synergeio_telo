"""Υπηρεσία διαχείρισης δελτίων εργασίας (Π3, Π5.2, Π6.2, Π6.3).

Θέση στο σχέδιο: Υποσύστημα 3 – Διαχείριση Δελτίων Εργασίας (Μέρος Δ.1, Κλάση WorkOrder).
Σκοπός: Διαχείριση κύκλου ζωής δελτίου εργασίας, έλεγχος χιλιομετρητή και υπολογισμός ΦΠΑ 24% με Decimal.
"""
from __future__ import annotations

import shutil
import uuid
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

from sqlalchemy import or_, select
from sqlalchemy.orm import joinedload

from database import SessionLocal, UPLOADS_DIR, ensure_directories
from models import (
    Customer,
    PHOTO_CATEGORIES,
    Photo,
    RECEIPT_TYPES,
    Role,
    ServiceTemplate,
    ShopSettings,
    SparePart,
    TemplatePart,
    User,
    Vehicle,
    WorkOrder,
    WorkOrderPart,
    WorkOrderStatus,
    round_money,
)
from .auth_service import require_role

MAX_PHOTO_BYTES = 5 * 1024 * 1024  # 5 MB (Π6.3, ΣΕ-14)
ALLOWED_PHOTO_EXTS = {".jpg", ".jpeg", ".png"}


def _get_vat_and_rate(session) -> tuple[Decimal, Decimal]:
    settings = session.scalar(select(ShopSettings).order_by(ShopSettings.id.asc()))
    if settings is None:
        return Decimal("0.24"), Decimal("40.00")
    return Decimal(str(settings.vat_rate)), Decimal(str(settings.hourly_rate))


def _check_odometer(session, vehicle_id: int, new_km: int, justification: str, exclude_wo_id: int | None = None) -> tuple[int, str]:
    try:
        km = int(new_km)
    except (TypeError, ValueError):
        raise ValueError("Η ένδειξη χιλιομετρητή πρέπει να είναι ακέραιος αριθμός.")
    if not (0 <= km <= 9_999_999):
        raise ValueError("Η ένδειξη χιλιομετρητή πρέπει να είναι μεταξύ 0 και 9.999.999 km.")

    stmt = select(WorkOrder).where(WorkOrder.vehicle_id == vehicle_id)
    if exclude_wo_id is not None:
        stmt = stmt.where(WorkOrder.id != exclude_wo_id)
    stmt = stmt.order_by(WorkOrder.entry_date.desc(), WorkOrder.id.desc())
    prev = session.scalars(stmt).first()

    just = (justification or "").strip()
    if prev is not None and km < prev.odometer_km:
        if len(just) < 5:
            raise ValueError(
                f"Η νέα ένδειξη ({km:,} km) είναι μικρότερη από την προηγούμενη ({prev.odometer_km:,} km). "
                "Απαιτείται αιτιολόγηση (τουλάχιστον 5 χαρακτήρες)."
            )
        if len(just) > 300:
            raise ValueError("Η αιτιολόγηση χιλιομέτρων δεν πρέπει να υπερβαίνει τους 300 χαρακτήρες.")
    return km, just


def _validate_image_file(path: Path) -> str:
    if not path.exists() or not path.is_file():
        raise ValueError("Το επιλεγμένο αρχείο εικόνας δεν βρέθηκε.")
    ext = path.suffix.lower()
    if ext not in ALLOWED_PHOTO_EXTS:
        raise ValueError("Επιτρέπονται μόνο αρχεία εικόνας JPEG (.jpg, .jpeg) ή PNG (.png).")
    size = path.stat().st_size
    if size <= 0:
        raise ValueError("Το αρχείο εικόνας είναι κενό.")
    if size > MAX_PHOTO_BYTES:
        mb = size / (1024 * 1024)
        raise ValueError(
            f"Το μέγεθος της φωτογραφίας ({mb:.2f} MB) υπερβαίνει το όριο των 5 MB."
        )
    header = path.read_bytes()[:12]
    is_jpeg = header.startswith(b"\xff\xd8\xff")
    is_png = header.startswith(b"\x89PNG\r\n\x1a\n")
    if not (is_jpeg or is_png):
        raise ValueError("Το αρχείο δεν είναι έγκυρη εικόνα JPEG ή PNG.")
    return ".jpg" if is_jpeg else ".png"


def _load_wo_full(session, work_order_id: int) -> WorkOrder | None:
    stmt = (
        select(WorkOrder)
        .options(
            joinedload(WorkOrder.vehicle).joinedload(Vehicle.customer),
            joinedload(WorkOrder.mechanic),
            joinedload(WorkOrder.parts).joinedload(WorkOrderPart.spare_part),
            joinedload(WorkOrder.photos),
        )
        .where(WorkOrder.id == work_order_id)
    )
    return session.scalars(stmt).unique().first()


def list_work_orders(status: str | None = None, only_today: bool = False, search: str = "") -> list[WorkOrder]:
    with SessionLocal() as session:
        stmt = (
            select(WorkOrder)
            .join(Vehicle)
            .join(Customer)
            .options(
                joinedload(WorkOrder.vehicle).joinedload(Vehicle.customer),
                joinedload(WorkOrder.mechanic),
                joinedload(WorkOrder.parts).joinedload(WorkOrderPart.spare_part),
                joinedload(WorkOrder.photos),
            )
            .order_by(WorkOrder.entry_date.desc(), WorkOrder.id.desc())
        )
        if status in {WorkOrderStatus.PENDING.value, WorkOrderStatus.CLOSED.value}:
            stmt = stmt.where(WorkOrder.status == status)
        if only_today:
            stmt = stmt.where(WorkOrder.entry_date == date.today())
        term = (search or "").strip()
        if term:
            like = f"%{term}%"
            stmt = stmt.where(
                or_(
                    Vehicle.plate_number.ilike(like),
                    Vehicle.brand.ilike(like),
                    Vehicle.model.ilike(like),
                    Customer.full_name.ilike(like),
                    Customer.afm.ilike(like),
                    WorkOrder.complaint.ilike(like),
                    WorkOrder.diagnosis.ilike(like),
                    WorkOrder.tasks.ilike(like),
                    WorkOrder.receipt_number.ilike(like),
                )
            )
        return list(session.scalars(stmt).unique().all())


def get_work_order(work_order_id: int) -> WorkOrder | None:
    with SessionLocal() as session:
        return _load_wo_full(session, work_order_id)


def open_work_order(
    current_user: User,
    vehicle_id: int,
    entry_date: date,
    odometer_km: int,
    odometer_justification: str,
    complaint: str,
    mechanic_id: int | None = None,
) -> WorkOrder:
    """Άνοιγμα νέου εκκρεμούς δελτίου εργασίας με έλεγχο χιλιομετρητή (Π3.1, Π5.1, Π5.2)."""
    require_role(current_user, (Role.OWNER.value, Role.RECEPTION.value))
    if entry_date > date.today():
        raise ValueError("Η ημερομηνία εισόδου δεν μπορεί να είναι μελλοντική.")
    comp = (complaint or "").strip()
    if not (5 <= len(comp) <= 1000):
        raise ValueError("Η περιγραφή βλάβης πρέπει να έχει 5–1000 χαρακτήρες.")

    with SessionLocal() as session:
        if session.get(Vehicle, vehicle_id) is None:
            raise ValueError("Το όχημα δεν βρέθηκε.")
        km, just = _check_odometer(session, vehicle_id, odometer_km, odometer_justification)
        _, hourly_rate = _get_vat_and_rate(session)
        wo = WorkOrder(
            vehicle_id=vehicle_id,
            mechanic_id=mechanic_id,
            entry_date=entry_date,
            odometer_km=km,
            odometer_justification=just,
            complaint=comp,
            applied_hourly_rate=hourly_rate,
            status=WorkOrderStatus.PENDING.value,
        )
        session.add(wo)
        session.commit()
        return _load_wo_full(session, wo.id)


def update_work_order_technical(
    current_user: User,
    work_order_id: int,
    diagnosis: str,
    tasks: str,
    labor_hours: Decimal | str | float,
    mechanic_id: int | None = None,
    odometer_km: int | None = None,
    odometer_justification: str | None = None,
) -> WorkOrder:
    """Καταχώριση διάγνωσης, εργασιών και ωρών σε εκκρεμές δελτίο (Π3.2, ΣΕ-06)."""
    require_role(current_user, (Role.OWNER.value, Role.MECHANIC.value))

    diag = (diagnosis or "").strip()
    if diag and not (5 <= len(diag) <= 1000):
        raise ValueError("Η διάγνωση πρέπει να έχει 5–1000 χαρακτήρες (ή να παραμείνει κενή).")
    tasks_c = (tasks or "").strip()
    try:
        hrs = round_money(Decimal(str(labor_hours).strip().replace(",", ".")))
    except (InvalidOperation, ValueError):
        raise ValueError("Μη έγκυρες ώρες εργασίας.")
    if hrs < Decimal("0.00") or hrs > Decimal("500.00"):
        raise ValueError("Οι ώρες εργασίας πρέπει να είναι μεταξύ 0,00 και 500,00.")
    if hrs > Decimal("0.00"):
        # Βήμα 0.25 (Π3.2)
        if (hrs * 100) % 25 != 0:
            raise ValueError("Οι ώρες εργασίας πρέπει να είναι σε βήμα 0,25 (π.χ. 0,25, 0,50, 1,25).")

    with SessionLocal() as session:
        wo = _load_wo_full(session, work_order_id)
        if wo is None:
            raise ValueError("Το δελτίο εργασίας δεν βρέθηκε.")
        if wo.is_closed:
            raise ValueError("Το δελτίο εργασίας είναι «Κλειστό» και δεν επιτρέπεται η τροποποίησή του.")

        if odometer_km is not None:
            km, just = _check_odometer(
                session,
                wo.vehicle_id,
                odometer_km,
                odometer_justification if odometer_justification is not None else wo.odometer_justification,
                exclude_wo_id=wo.id,
            )
            wo.odometer_km = km
            wo.odometer_justification = just

        wo.diagnosis = diag
        wo.tasks = tasks_c
        wo.labor_hours = hrs
        if mechanic_id is not None:
            wo.mechanic_id = mechanic_id
        elif wo.mechanic_id is None and current_user.role == Role.MECHANIC.value:
            wo.mechanic_id = current_user.id

        vat_rate, current_rate = _get_vat_and_rate(session)
        wo.applied_hourly_rate = current_rate
        wo.calculate_totals(vat_rate)
        session.commit()
        return _load_wo_full(session, wo.id)


def add_or_update_part(
    current_user: User,
    work_order_id: int,
    spare_part_id: int,
    quantity: int,
) -> WorkOrder:
    require_role(current_user, (Role.OWNER.value, Role.MECHANIC.value))
    try:
        qty = int(quantity)
    except (TypeError, ValueError):
        raise ValueError("Η ποσότητα πρέπει να είναι ακέραιος αριθμός.")
    if qty < 1:
        raise ValueError("Η ποσότητα πρέπει να είναι τουλάχιστον 1.")

    with SessionLocal() as session:
        wo = _load_wo_full(session, work_order_id)
        if wo is None:
            raise ValueError("Το δελτίο εργασίας δεν βρέθηκε.")
        if wo.is_closed:
            raise ValueError("Το δελτίο εργασίας είναι «Κλειστό» και δεν επιτρέπεται η προσθήκη ανταλλακτικών.")
        part = session.get(SparePart, spare_part_id)
        if part is None:
            raise ValueError("Το ανταλλακτικό δεν υπάρχει στον κατάλογο.")

        existing = next((p for p in wo.parts if p.spare_part_id == spare_part_id), None)
        if existing:
            existing.quantity += qty
            existing.unit_price_snapshot = part.unit_price
        else:
            wo.parts.append(
                WorkOrderPart(
                    spare_part_id=part.id,
                    quantity=qty,
                    unit_price_snapshot=part.unit_price,
                )
            )
        vat_rate, current_rate = _get_vat_and_rate(session)
        wo.applied_hourly_rate = current_rate
        wo.calculate_totals(vat_rate)
        session.commit()
        return _load_wo_full(session, wo.id)


def remove_part(current_user: User, work_order_id: int, work_order_part_id: int) -> WorkOrder:
    require_role(current_user, (Role.OWNER.value, Role.MECHANIC.value))
    with SessionLocal() as session:
        wo = _load_wo_full(session, work_order_id)
        if wo is None:
            raise ValueError("Το δελτίο εργασίας δεν βρέθηκε.")
        if wo.is_closed:
            raise ValueError("Το δελτίο εργασίας είναι «Κλειστό» και δεν επιτρέπεται η τροποποίησή του.")
        target = next((p for p in wo.parts if p.id == work_order_part_id), None)
        if target is None:
            raise ValueError("Η γραμμή ανταλλακτικού δεν βρέθηκε.")
        wo.parts.remove(target)
        vat_rate, current_rate = _get_vat_and_rate(session)
        wo.applied_hourly_rate = current_rate
        wo.calculate_totals(vat_rate)
        session.commit()
        return _load_wo_full(session, wo.id)


def apply_template(current_user: User, work_order_id: int, template_id: int) -> WorkOrder:
    """Εφαρμογή προτύπου εργασιών σε εκκρεμές δελτίο (Π6.2, ΣΕ-13)."""
    require_role(current_user, (Role.OWNER.value, Role.MECHANIC.value))
    with SessionLocal() as session:
        wo = _load_wo_full(session, work_order_id)
        if wo is None:
            raise ValueError("Το δελτίο εργασίας δεν βρέθηκε.")
        if wo.is_closed:
            raise ValueError("Το δελτίο εργασίας είναι «Κλειστό». Δεν μπορεί να εφαρμοστεί πρότυπο.")

        tpl = session.scalars(
            select(ServiceTemplate)
            .options(joinedload(ServiceTemplate.parts).joinedload(TemplatePart.spare_part))
            .where(ServiceTemplate.id == template_id)
        ).unique().first()
        if tpl is None:
            raise ValueError("Το πρότυπο εργασιών δεν βρέθηκε.")

        block = f"[{tpl.name}]\n{tpl.tasks_description}"
        wo.tasks = f"{wo.tasks}\n\n{block}".strip() if wo.tasks.strip() else block
        wo.labor_hours = round_money(Decimal(str(wo.labor_hours)) + Decimal(str(tpl.estimated_hours)))

        for tp in tpl.parts:
            existing = next((p for p in wo.parts if p.spare_part_id == tp.spare_part_id), None)
            if existing:
                existing.quantity += tp.quantity
                existing.unit_price_snapshot = tp.spare_part.unit_price
            else:
                wo.parts.append(
                    WorkOrderPart(
                        spare_part_id=tp.spare_part_id,
                        quantity=tp.quantity,
                        unit_price_snapshot=tp.spare_part.unit_price,
                    )
                )

        if wo.mechanic_id is None and current_user.role == Role.MECHANIC.value:
            wo.mechanic_id = current_user.id
        vat_rate, current_rate = _get_vat_and_rate(session)
        wo.applied_hourly_rate = current_rate
        wo.calculate_totals(vat_rate)
        session.commit()
        return _load_wo_full(session, wo.id)


def attach_photo(
    current_user: User,
    work_order_id: int,
    source_path: str | Path,
    category: str,
    caption: str = "",
) -> Photo:
    """Επισύναψη φωτογραφίας JPEG/PNG <= 5 MB σε εκκρεμές δελτίο (Π6.3, ΣΕ-14)."""
    if current_user is None:
        raise PermissionError("Απαιτείται σύνδεση χρήστη.")
    if category not in PHOTO_CATEGORIES:
        raise ValueError("Μη έγκυρη κατηγορία φωτογραφίας.")
    cap = (caption or "").strip()
    if len(cap) > 200:
        raise ValueError("Η λεζάντα δεν πρέπει να υπερβαίνει τους 200 χαρακτήρες.")

    src = Path(source_path)
    safe_ext = _validate_image_file(src)

    with SessionLocal() as session:
        wo = session.get(WorkOrder, work_order_id)
        if wo is None:
            raise ValueError("Το δελτίο εργασίας δεν βρέθηκε.")
        if wo.is_closed:
            raise ValueError("Το δελτίο είναι «Κλειστό» και δεν επιτρέπεται η προσθήκη φωτογραφιών.")

        ensure_directories()
        dest_name = f"wo_{work_order_id}_{uuid.uuid4().hex[:10]}{safe_ext}"
        dest = UPLOADS_DIR / dest_name
        shutil.copy2(src, dest)

        photo = Photo(
            work_order_id=work_order_id,
            file_path=str(dest.relative_to(UPLOADS_DIR.parent).as_posix()),
            category=category,
            caption=cap,
            uploaded_at=datetime.now(),
        )
        session.add(photo)
        session.commit()
        session.refresh(photo)
        return photo


def delete_photo(current_user: User, photo_id: int) -> None:
    if current_user is None:
        raise PermissionError("Απαιτείται σύνδεση χρήστη.")
    with SessionLocal() as session:
        photo = session.get(Photo, photo_id)
        if photo is None:
            raise ValueError("Η φωτογραφία δεν βρέθηκε.")
        wo = session.get(WorkOrder, photo.work_order_id)
        if wo and wo.is_closed:
            raise ValueError("Το δελτίο είναι «Κλειστό» και δεν επιτρέπεται η διαγραφή φωτογραφιών.")
        abs_path = UPLOADS_DIR.parent / photo.file_path
        session.delete(photo)
        session.commit()
        if abs_path.exists():
            try:
                abs_path.unlink()
            except OSError:
                pass


def close_work_order(
    current_user: User,
    work_order_id: int,
    exit_date: date,
    receipt_type: str,
    receipt_number: str,
) -> WorkOrder:
    """Υπολογισμός ΦΠΑ 24% με Decimal (ROUND_HALF_UP) και οριστικό κλείδωμα δελτίου (Π3.3, UC-8)."""
    require_role(current_user, (Role.OWNER.value, Role.RECEPTION.value))
    if receipt_type not in RECEIPT_TYPES:
        raise ValueError("Επιλέξτε τύπο παραστατικού (Απόδειξη ή Τιμολόγιο).")
    rno = (receipt_number or "").strip()
    if not (1 <= len(rno) <= 30):
        raise ValueError("Ο αριθμός παραστατικού πρέπει να έχει 1–30 χαρακτήρες.")

    with SessionLocal() as session:
        wo = _load_wo_full(session, work_order_id)
        if wo is None:
            raise ValueError("Το δελτίο εργασίας δεν βρέθηκε.")
        if wo.is_closed:
            raise ValueError("Το δελτίο εργασίας είναι ήδη «Κλειστό».")
        if exit_date < wo.entry_date:
            raise ValueError("Η ημερομηνία εξόδου δεν μπορεί να είναι προγενέστερη της ημερομηνίας εισόδου.")
        if Decimal(str(wo.labor_hours)) <= Decimal("0.00") and len(wo.parts) == 0:
            raise ValueError("Το δελτίο πρέπει να περιέχει ώρες εργασίας ή/και ανταλλακτικά πριν κλείσει.")

        vat_rate, current_rate = _get_vat_and_rate(session)
        wo.applied_hourly_rate = current_rate
        wo.calculate_totals(vat_rate)
        wo.exit_date = exit_date
        wo.receipt_type = receipt_type
        wo.receipt_number = rno
        wo.status = WorkOrderStatus.CLOSED.value
        session.commit()
        return _load_wo_full(session, wo.id)
