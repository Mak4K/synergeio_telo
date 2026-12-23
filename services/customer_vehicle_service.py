"""Υπηρεσία διαχείρισης πελατών, οχημάτων, σημειώσεων και ιστορικού χιλιομέτρων (Π1, Π2, Π4, Π5.1)."""
from __future__ import annotations

import re
from datetime import date, datetime

from sqlalchemy import or_, select
from sqlalchemy.orm import joinedload

from database import SessionLocal
from models import (
    Customer,
    FUEL_TYPES,
    NoteStatus,
    Role,
    User,
    Vehicle,
    VehicleNote,
    WorkOrder,
)
from .auth_service import require_role

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")


def is_valid_email(email: str) -> bool:
    return bool(EMAIL_REGEX.fullmatch((email or "").strip()))


def _clean_digits(value: str) -> str:
    return re.sub(r"[\s\-()]+", "", (value or "").strip())


def _validate_customer_fields(full_name: str, afm: str, phone: str, email: str, address: str) -> tuple[str, str, str, str, str]:
    fname = (full_name or "").strip()
    afm_c = (afm or "").strip()
    phone_c = _clean_digits(phone)
    email_c = (email or "").strip()
    addr = (address or "").strip()

    if not (3 <= len(fname) <= 120):
        raise ValueError("Το ονοματεπώνυμο/επωνυμία πρέπει να έχει 3–120 χαρακτήρες.")
    if not re.fullmatch(r"\d{9}", afm_c):
        raise ValueError("Μη έγκυρο ΑΦΜ. Πρέπει να αποτελείται από ακριβώς 9 ψηφία.")
    if not re.fullmatch(r"\d{10,15}", phone_c):
        raise ValueError("Μη έγκυρο τηλέφωνο. Πρέπει να έχει 10–15 ψηφία.")
    if email_c and not is_valid_email(email_c):
        raise ValueError("Μη έγκυρη μορφή e-mail.")
    if not (5 <= len(addr) <= 150):
        raise ValueError("Η διεύθυνση πρέπει να έχει 5–150 χαρακτήρες.")
    return fname, afm_c, phone_c, email_c, addr


def list_customers(search: str = "") -> list[Customer]:
    with SessionLocal() as session:
        stmt = select(Customer).options(joinedload(Customer.vehicles)).order_by(Customer.full_name.asc())
        term = (search or "").strip()
        if term:
            like = f"%{term}%"
            stmt = stmt.where(
                or_(
                    Customer.full_name.ilike(like),
                    Customer.afm.ilike(like),
                    Customer.phone.ilike(like),
                    Customer.email.ilike(like),
                )
            )
        return list(session.scalars(stmt).unique().all())


def get_customer(customer_id: int) -> Customer | None:
    with SessionLocal() as session:
        stmt = (
            select(Customer)
            .options(joinedload(Customer.vehicles))
            .where(Customer.id == customer_id)
        )
        return session.scalars(stmt).unique().first()


def create_customer(
    current_user: User,
    full_name: str,
    afm: str,
    phone: str,
    email: str,
    address: str,
) -> Customer:
    require_role(current_user, (Role.OWNER.value, Role.RECEPTION.value))
    fname, afm_c, phone_c, email_c, addr = _validate_customer_fields(full_name, afm, phone, email, address)

    with SessionLocal() as session:
        if session.scalar(select(Customer.id).where(Customer.afm == afm_c)):
            raise ValueError(f"Υπάρχει ήδη πελάτης με ΑΦΜ «{afm_c}».")
        customer = Customer(full_name=fname, afm=afm_c, phone=phone_c, email=email_c, address=addr)
        session.add(customer)
        session.commit()
        session.refresh(customer)
        return customer


def update_customer(
    current_user: User,
    customer_id: int,
    full_name: str,
    afm: str,
    phone: str,
    email: str,
    address: str,
) -> Customer:
    require_role(current_user, (Role.OWNER.value, Role.RECEPTION.value))
    fname, afm_c, phone_c, email_c, addr = _validate_customer_fields(full_name, afm, phone, email, address)

    with SessionLocal() as session:
        customer = session.get(Customer, customer_id)
        if customer is None:
            raise ValueError("Ο πελάτης δεν βρέθηκε.")
        dup = session.scalar(select(Customer.id).where(Customer.afm == afm_c, Customer.id != customer_id))
        if dup:
            raise ValueError(f"Το ΑΦΜ «{afm_c}» ανήκει ήδη σε άλλον πελάτη.")
        customer.full_name = fname
        customer.afm = afm_c
        customer.phone = phone_c
        customer.email = email_c
        customer.address = addr
        session.commit()
        session.refresh(customer)
        return customer


def anonymize_customer(current_user: User, customer_id: int) -> Customer:
    """Ανωνυμοποίηση πελάτη κατόπιν αιτήματος GDPR (ΜΛ8.2)."""
    require_role(current_user, (Role.OWNER.value,))
    with SessionLocal() as session:
        customer = session.get(Customer, customer_id)
        if customer is None:
            raise ValueError("Ο πελάτης δεν βρέθηκε.")
        customer.anonymize()
        session.commit()
        session.refresh(customer)
        return customer


def _validate_vehicle_fields(
    plate_number: str,
    vin: str,
    brand: str,
    model: str,
    first_reg_date: date,
    fuel_type: str,
    engine_cc: int,
) -> tuple[str, str, str, str, date, str, int]:
    plate = (plate_number or "").strip().upper().replace(" ", "")
    vin_c = (vin or "").strip().upper().replace(" ", "")
    brand_c = (brand or "").strip()
    model_c = (model or "").strip()
    fuel_c = (fuel_type or "").strip()

    if not (4 <= len(plate) <= 12):
        raise ValueError("Ο αριθμός κυκλοφορίας πρέπει να έχει 4–12 χαρακτήρες.")
    if len(vin_c) != 17:
        raise ValueError("Ο αριθμός πλαισίου (VIN) πρέπει να έχει ακριβώς 17 χαρακτήρες.")
    if not (2 <= len(brand_c) <= 40):
        raise ValueError("Η μάρκα πρέπει να έχει 2–40 χαρακτήρες.")
    if not (1 <= len(model_c) <= 50):
        raise ValueError("Το μοντέλο πρέπει να έχει 1–50 χαρακτήρες.")
    if first_reg_date > date.today():
        raise ValueError("Η ημερομηνία 1ης άδειας δεν μπορεί να είναι μελλοντική.")
    if fuel_c not in FUEL_TYPES:
        raise ValueError("Μη έγκυρος τύπος καυσίμου.")
    try:
        cc = int(engine_cc)
    except (TypeError, ValueError):
        raise ValueError("Ο κυβισμός πρέπει να είναι ακέραιος αριθμός.")
    if not (0 <= cc <= 10000):
        raise ValueError("Ο κυβισμός πρέπει να είναι μεταξύ 0 και 10.000 cm³.")
    return plate, vin_c, brand_c, model_c, first_reg_date, fuel_c, cc


def list_vehicles(search: str = "", customer_id: int | None = None) -> list[Vehicle]:
    with SessionLocal() as session:
        stmt = (
            select(Vehicle)
            .options(joinedload(Vehicle.customer), joinedload(Vehicle.work_orders))
            .join(Customer)
            .order_by(Vehicle.plate_number.asc())
        )
        if customer_id is not None:
            stmt = stmt.where(Vehicle.customer_id == customer_id)
        term = (search or "").strip()
        if term:
            like = f"%{term}%"
            stmt = stmt.where(
                or_(
                    Vehicle.plate_number.ilike(like),
                    Vehicle.vin.ilike(like),
                    Vehicle.brand.ilike(like),
                    Vehicle.model.ilike(like),
                    Customer.full_name.ilike(like),
                    Customer.afm.ilike(like),
                )
            )
        return list(session.scalars(stmt).unique().all())


def get_vehicle(vehicle_id: int) -> Vehicle | None:
    with SessionLocal() as session:
        stmt = (
            select(Vehicle)
            .options(
                joinedload(Vehicle.customer),
                joinedload(Vehicle.notes).joinedload(VehicleNote.author),
                joinedload(Vehicle.work_orders).joinedload(WorkOrder.mechanic),
                joinedload(Vehicle.work_orders).joinedload(WorkOrder.parts),
            )
            .where(Vehicle.id == vehicle_id)
        )
        return session.scalars(stmt).unique().first()


def create_vehicle(
    current_user: User,
    customer_id: int,
    plate_number: str,
    vin: str,
    brand: str,
    model: str,
    first_reg_date: date,
    fuel_type: str,
    engine_cc: int,
) -> Vehicle:
    require_role(current_user, (Role.OWNER.value, Role.RECEPTION.value))
    plate, vin_c, brand_c, model_c, reg_date, fuel_c, cc = _validate_vehicle_fields(
        plate_number, vin, brand, model, first_reg_date, fuel_type, engine_cc
    )

    with SessionLocal() as session:
        if session.get(Customer, customer_id) is None:
            raise ValueError("Ο επιλεγμένος πελάτης δεν βρέθηκε.")
        if session.scalar(select(Vehicle.id).where(Vehicle.plate_number == plate)):
            raise ValueError(f"Ο αριθμός κυκλοφορίας «{plate}» υπάρχει ήδη.")
        if session.scalar(select(Vehicle.id).where(Vehicle.vin == vin_c)):
            raise ValueError(f"Ο αριθμός πλαισίου (VIN) «{vin_c}» υπάρχει ήδη.")
        vehicle = Vehicle(
            customer_id=customer_id,
            plate_number=plate,
            vin=vin_c,
            brand=brand_c,
            model=model_c,
            first_reg_date=reg_date,
            fuel_type=fuel_c,
            engine_cc=cc,
        )
        session.add(vehicle)
        session.commit()
        session.refresh(vehicle)
        return vehicle


def update_vehicle(
    current_user: User,
    vehicle_id: int,
    customer_id: int,
    plate_number: str,
    vin: str,
    brand: str,
    model: str,
    first_reg_date: date,
    fuel_type: str,
    engine_cc: int,
) -> Vehicle:
    require_role(current_user, (Role.OWNER.value, Role.RECEPTION.value))
    plate, vin_c, brand_c, model_c, reg_date, fuel_c, cc = _validate_vehicle_fields(
        plate_number, vin, brand, model, first_reg_date, fuel_type, engine_cc
    )

    with SessionLocal() as session:
        vehicle = session.get(Vehicle, vehicle_id)
        if vehicle is None:
            raise ValueError("Το όχημα δεν βρέθηκε.")
        if session.get(Customer, customer_id) is None:
            raise ValueError("Ο επιλεγμένος πελάτης δεν βρέθηκε.")
        if session.scalar(select(Vehicle.id).where(Vehicle.plate_number == plate, Vehicle.id != vehicle_id)):
            raise ValueError(f"Ο αριθμός κυκλοφορίας «{plate}» υπάρχει ήδη.")
        if session.scalar(select(Vehicle.id).where(Vehicle.vin == vin_c, Vehicle.id != vehicle_id)):
            raise ValueError(f"Ο αριθμός πλαισίου (VIN) «{vin_c}» υπάρχει ήδη.")
        vehicle.customer_id = customer_id
        vehicle.plate_number = plate
        vehicle.vin = vin_c
        vehicle.brand = brand_c
        vehicle.model = model_c
        vehicle.first_reg_date = reg_date
        vehicle.fuel_type = fuel_c
        vehicle.engine_cc = cc
        session.commit()
        session.refresh(vehicle)
        return vehicle


def get_odometer_history(vehicle_id: int) -> list[dict]:
    """Υπολογίζει τη χρονική μεταβολή Δkm και km/μήνα για κάθε επίσκεψη (Π5.1)."""
    with SessionLocal() as session:
        stmt = (
            select(WorkOrder)
            .where(WorkOrder.vehicle_id == vehicle_id)
            .order_by(WorkOrder.entry_date.asc(), WorkOrder.id.asc())
        )
        orders = list(session.scalars(stmt).all())

    rows: list[dict] = []
    prev_km: int | None = None
    prev_date: date | None = None
    for wo in orders:
        delta: int | None = None
        km_per_month: float | None = None
        if prev_km is not None and prev_date is not None:
            delta = wo.odometer_km - prev_km
            days = (wo.entry_date - prev_date).days
            if days > 0:
                km_per_month = round(delta / (days / 30.4375), 1)
        rows.append(
            {
                "work_order_id": wo.id,
                "entry_date": wo.entry_date,
                "odometer_km": wo.odometer_km,
                "delta_km": delta,
                "km_per_month": km_per_month,
                "justification": wo.odometer_justification,
                "status_label": wo.status_label,
                "decreased": (delta is not None and delta < 0),
            }
        )
        prev_km = wo.odometer_km
        prev_date = wo.entry_date
    rows.reverse()
    return rows


def list_notes(vehicle_id: int) -> list[VehicleNote]:
    with SessionLocal() as session:
        stmt = (
            select(VehicleNote)
            .options(joinedload(VehicleNote.author))
            .where(VehicleNote.vehicle_id == vehicle_id)
            .order_by(VehicleNote.created_at.desc(), VehicleNote.id.desc())
        )
        return list(session.scalars(stmt).all())


def add_note(current_user: User, vehicle_id: int, text: str) -> VehicleNote:
    """Προσθήκη προσωρινής σημείωσης οχήματος (Π4.1)."""
    if current_user is None:
        raise PermissionError("Απαιτείται σύνδεση χρήστη.")
    cleaned = (text or "").strip()
    if not (1 <= len(cleaned) <= 1000):
        raise ValueError("Το κείμενο σημείωσης πρέπει να έχει 1–1000 χαρακτήρες.")
    with SessionLocal() as session:
        if session.get(Vehicle, vehicle_id) is None:
            raise ValueError("Το όχημα δεν βρέθηκε.")
        note = VehicleNote(
            vehicle_id=vehicle_id,
            author_id=current_user.id,
            text=cleaned,
            status=NoteStatus.DRAFT.value,
            created_at=datetime.now(),
        )
        session.add(note)
        session.commit()
        session.refresh(note)
        return note


def update_note(current_user: User, note_id: int, text: str) -> VehicleNote:
    """Επεξεργασία μόνο προσωρινής σημείωσης (Π4.1)."""
    if current_user is None:
        raise PermissionError("Απαιτείται σύνδεση χρήστη.")
    cleaned = (text or "").strip()
    if not (1 <= len(cleaned) <= 1000):
        raise ValueError("Το κείμενο σημείωσης πρέπει να έχει 1–1000 χαρακτήρες.")
    with SessionLocal() as session:
        note = session.get(VehicleNote, note_id)
        if note is None:
            raise ValueError("Η σημείωση δεν βρέθηκε.")
        if note.status == NoteStatus.FINAL.value:
            raise ValueError("Η σημείωση είναι «Οριστική» και δεν επιτρέπεται η επεξεργασία της.")
        note.text = cleaned
        session.commit()
        session.refresh(note)
        return note


def delete_note(current_user: User, note_id: int) -> None:
    """Διαγραφή μόνο προσωρινής σημείωσης (Π4.1, ΣΕ-10)."""
    if current_user is None:
        raise PermissionError("Απαιτείται σύνδεση χρήστη.")
    with SessionLocal() as session:
        note = session.get(VehicleNote, note_id)
        if note is None:
            raise ValueError("Η σημείωση δεν βρέθηκε.")
        if note.status == NoteStatus.FINAL.value:
            raise ValueError("Η σημείωση είναι «Οριστική» και δεν επιτρέπεται η διαγραφή της.")
        session.delete(note)
        session.commit()


def finalize_note(current_user: User, note_id: int) -> VehicleNote:
    """Οριστικοποίηση σημείωσης: κλειδώνει μόνιμα (Π4.2)."""
    if current_user is None:
        raise PermissionError("Απαιτείται σύνδεση χρήστη.")
    with SessionLocal() as session:
        note = session.get(VehicleNote, note_id)
        if note is None:
            raise ValueError("Η σημείωση δεν βρέθηκε.")
        note.finalize()
        session.commit()
        session.refresh(note)
        return note
