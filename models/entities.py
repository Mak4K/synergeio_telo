"""ORM οντότητες SQLAlchemy σύμφωνα με το Διάγραμμα Κλάσεων (Μέρος Δ.2.3 & Ε.2.2)."""
from __future__ import annotations

import enum
import re
from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP

import bcrypt
from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    TypeDecorator,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database import Base

TWO_PLACES = Decimal("0.01")


def round_money(value: Decimal | int | str) -> Decimal:
    """Στρογγυλοποίηση ποσών στα 2 δεκαδικά ψηφία με ROUND_HALF_UP (ΜΛ8.1)."""
    return Decimal(str(value)).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


class ExactDecimal(TypeDecorator):
    """Αποθηκεύει Decimal ως κείμενο στη SQLite για αποφυγή σφαλμάτων κινητής υποδιαστολής."""

    impl = String(32)
    cache_ok = True

    def __init__(self, places: int = 2, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._quant = Decimal("10") ** -places

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        d = Decimal(str(value)).quantize(self._quant, rounding=ROUND_HALF_UP)
        return str(d)

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        return Decimal(str(value)).quantize(self._quant, rounding=ROUND_HALF_UP)


class Role(str, enum.Enum):
    OWNER = "OWNER"
    RECEPTION = "RECEPTION"
    MECHANIC = "MECHANIC"


class WorkOrderStatus(str, enum.Enum):
    PENDING = "PENDING"
    CLOSED = "CLOSED"


class NoteStatus(str, enum.Enum):
    DRAFT = "DRAFT"
    FINAL = "FINAL"


ROLE_LABELS = {
    Role.OWNER.value: "Ιδιοκτήτης",
    Role.RECEPTION.value: "Υπάλληλος Υποδοχής",
    Role.MECHANIC.value: "Μηχανικός",
}

STATUS_LABELS = {
    WorkOrderStatus.PENDING.value: "Εκκρεμές",
    WorkOrderStatus.CLOSED.value: "Κλειστό",
}

NOTE_STATUS_LABELS = {
    NoteStatus.DRAFT.value: "Προσωρινή",
    NoteStatus.FINAL.value: "Οριστική",
}

FUEL_TYPES = [
    "Βενζίνη",
    "Πετρέλαιο",
    "Υγραέριο",
    "Φυσικό αέριο",
    "Υβριδικό",
    "Ηλεκτρικό",
]

RECEIPT_TYPES = ["Απόδειξη", "Τιμολόγιο"]
PHOTO_CATEGORIES = ["Παραλαβή", "Βλάβη"]


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    full_name: Mapped[str] = mapped_column(String(80), nullable=False)
    username: Mapped[str] = mapped_column(String(25), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_login: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    work_orders: Mapped[list["WorkOrder"]] = relationship(back_populates="mechanic")
    notes: Mapped[list["VehicleNote"]] = relationship(back_populates="author")

    def set_password(self, plain: str) -> None:
        hashed = bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt())
        self.password_hash = hashed.decode("utf-8")

    def verify_password(self, plain: str) -> bool:
        try:
            return bcrypt.checkpw(plain.encode("utf-8"), self.password_hash.encode("utf-8"))
        except (ValueError, TypeError):
            return False

    @property
    def role_label(self) -> str:
        return ROLE_LABELS.get(self.role, self.role)


class ShopSettings(Base):
    __tablename__ = "shop_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    shop_name: Mapped[str] = mapped_column(
        String(120),
        default="Συνεργείο Αυτοκινήτων M&M Auto Service",
        nullable=False,
    )
    hourly_rate: Mapped[Decimal] = mapped_column(ExactDecimal(2), default=Decimal("40.00"), nullable=False)
    vat_rate: Mapped[Decimal] = mapped_column(ExactDecimal(2), default=Decimal("0.24"), nullable=False)
    smtp_host: Mapped[str] = mapped_column(String(120), default="smtp.demo.local (mock)", nullable=False)
    smtp_port: Mapped[int] = mapped_column(Integer, default=587, nullable=False)
    smtp_user: Mapped[str] = mapped_column(String(120), default="info@mm-autoservice.gr", nullable=False)
    phone: Mapped[str] = mapped_column(String(30), default="2510-223344", nullable=False)
    address: Mapped[str] = mapped_column(String(150), default="Λεωφ. Δημοκρατίας 45, Καβάλα", nullable=False)
    afm: Mapped[str] = mapped_column(String(9), default="099988877", nullable=False)

    def update_hourly_rate(self, rate: Decimal) -> None:
        d = round_money(rate)
        if d < Decimal("1.00") or d > Decimal("500.00"):
            raise ValueError("Η ωριαία χρέωση πρέπει να είναι μεταξύ 1,00 € και 500,00 €.")
        self.hourly_rate = d


class Customer(Base):
    __tablename__ = "customers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    afm: Mapped[str] = mapped_column(String(9), unique=True, nullable=False, index=True)
    phone: Mapped[str] = mapped_column(String(15), nullable=False)
    email: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    address: Mapped[str] = mapped_column(String(150), nullable=False)

    vehicles: Mapped[list["Vehicle"]] = relationship(
        back_populates="customer",
        order_by="Vehicle.plate_number",
    )

    def validate_afm(self) -> bool:
        return bool(re.fullmatch(r"\d{9}", (self.afm or "").strip()))

    def anonymize(self) -> None:
        """Ανωνυμοποίηση προσωπικών δεδομένων πελάτη (GDPR - ΜΛ8.2)."""
        self.full_name = f"Ανωνυμοποιημένος Πελάτης #{self.id}"
        self.afm = f"{self.id:09d}"
        self.phone = "0000000000"
        self.email = ""
        self.address = "Ανωνυμοποιημένη Διεύθυνση"


class Vehicle(Base):
    __tablename__ = "vehicles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), nullable=False, index=True)
    plate_number: Mapped[str] = mapped_column(String(12), unique=True, nullable=False, index=True)
    vin: Mapped[str] = mapped_column(String(17), unique=True, nullable=False, index=True)
    brand: Mapped[str] = mapped_column(String(40), nullable=False)
    model: Mapped[str] = mapped_column(String(50), nullable=False)
    first_reg_date: Mapped[date] = mapped_column(Date, nullable=False)
    fuel_type: Mapped[str] = mapped_column(String(30), nullable=False)
    engine_cc: Mapped[int] = mapped_column(Integer, nullable=False)

    customer: Mapped["Customer"] = relationship(back_populates="vehicles")
    notes: Mapped[list["VehicleNote"]] = relationship(
        back_populates="vehicle",
        order_by="desc(VehicleNote.created_at), desc(VehicleNote.id)",
        cascade="all, delete-orphan",
    )
    work_orders: Mapped[list["WorkOrder"]] = relationship(
        back_populates="vehicle",
        order_by="desc(WorkOrder.entry_date), desc(WorkOrder.id)",
    )

    def get_last_odometer(self, exclude_work_order_id: int | None = None) -> tuple[int | None, date | None]:
        """Επιστρέφει την τελευταία καταγεγραμμένη ένδειξη χιλιομετρητή και την ημερομηνία της."""
        candidates = [
            wo for wo in self.work_orders
            if exclude_work_order_id is None or wo.id != exclude_work_order_id
        ]
        if not candidates:
            return None, None
        candidates.sort(key=lambda w: (w.entry_date, w.id), reverse=True)
        latest = candidates[0]
        return latest.odometer_km, latest.entry_date

    def get_odometer_delta(self, new_km: int, exclude_work_order_id: int | None = None) -> int | None:
        last_km, _ = self.get_last_odometer(exclude_work_order_id=exclude_work_order_id)
        if last_km is None:
            return None
        return new_km - last_km


class VehicleNote(Base):
    __tablename__ = "vehicle_notes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id"), nullable=False, index=True)
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(15), default=NoteStatus.DRAFT.value, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, nullable=False)

    vehicle: Mapped["Vehicle"] = relationship(back_populates="notes")
    author: Mapped["User"] = relationship(back_populates="notes")

    def finalize(self) -> None:
        if self.status == NoteStatus.FINAL.value:
            raise ValueError("Η σημείωση είναι ήδη Οριστική.")
        self.status = NoteStatus.FINAL.value

    @property
    def status_label(self) -> str:
        return NOTE_STATUS_LABELS.get(self.status, self.status)


class SparePart(Base):
    __tablename__ = "spare_parts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    description: Mapped[str] = mapped_column(String(150), nullable=False)
    manufacturer: Mapped[str] = mapped_column(String(60), nullable=False)
    compatible_models: Mapped[str] = mapped_column(String(250), default="", nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(ExactDecimal(2), nullable=False)

    work_order_parts: Mapped[list["WorkOrderPart"]] = relationship(back_populates="spare_part")
    template_parts: Mapped[list["TemplatePart"]] = relationship(back_populates="spare_part")


class ServiceTemplate(Base):
    __tablename__ = "service_templates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    tasks_description: Mapped[str] = mapped_column(Text, nullable=False)
    estimated_hours: Mapped[Decimal] = mapped_column(ExactDecimal(2), nullable=False)

    parts: Mapped[list["TemplatePart"]] = relationship(
        back_populates="template",
        cascade="all, delete-orphan",
    )


class TemplatePart(Base):
    __tablename__ = "template_parts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    template_id: Mapped[int] = mapped_column(ForeignKey("service_templates.id"), nullable=False)
    spare_part_id: Mapped[int] = mapped_column(ForeignKey("spare_parts.id"), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    template: Mapped["ServiceTemplate"] = relationship(back_populates="parts")
    spare_part: Mapped["SparePart"] = relationship(back_populates="template_parts")


class WorkOrder(Base):
    __tablename__ = "work_orders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id"), nullable=False, index=True)
    mechanic_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    entry_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    exit_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    odometer_km: Mapped[int] = mapped_column(Integer, nullable=False)
    odometer_justification: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    complaint: Mapped[str] = mapped_column(Text, nullable=False)
    diagnosis: Mapped[str] = mapped_column(Text, default="", nullable=False)
    tasks: Mapped[str] = mapped_column(Text, default="", nullable=False)
    labor_hours: Mapped[Decimal] = mapped_column(ExactDecimal(2), default=Decimal("0.00"), nullable=False)
    applied_hourly_rate: Mapped[Decimal] = mapped_column(ExactDecimal(2), default=Decimal("40.00"), nullable=False)
    status: Mapped[str] = mapped_column(String(15), default=WorkOrderStatus.PENDING.value, nullable=False, index=True)
    receipt_type: Mapped[str] = mapped_column(String(20), default="", nullable=False)
    receipt_number: Mapped[str] = mapped_column(String(30), default="", nullable=False)
    net_total: Mapped[Decimal] = mapped_column(ExactDecimal(2), default=Decimal("0.00"), nullable=False)
    vat_amount: Mapped[Decimal] = mapped_column(ExactDecimal(2), default=Decimal("0.00"), nullable=False)
    grand_total: Mapped[Decimal] = mapped_column(ExactDecimal(2), default=Decimal("0.00"), nullable=False)
    email_sent_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    email_sent_to: Mapped[str] = mapped_column(String(120), default="", nullable=False)

    vehicle: Mapped["Vehicle"] = relationship(back_populates="work_orders")
    mechanic: Mapped["User | None"] = relationship(back_populates="work_orders")
    parts: Mapped[list["WorkOrderPart"]] = relationship(
        back_populates="work_order",
        cascade="all, delete-orphan",
    )
    photos: Mapped[list["Photo"]] = relationship(
        back_populates="work_order",
        cascade="all, delete-orphan",
    )

    @property
    def status_label(self) -> str:
        return STATUS_LABELS.get(self.status, self.status)

    @property
    def is_closed(self) -> bool:
        return self.status == WorkOrderStatus.CLOSED.value

    def labor_subtotal(self) -> Decimal:
        return round_money(Decimal(str(self.labor_hours)) * Decimal(str(self.applied_hourly_rate)))

    def parts_subtotal(self) -> Decimal:
        total = Decimal("0.00")
        for p in self.parts:
            total += p.line_total()
        return round_money(total)

    def calculate_totals(self, vat_rate: Decimal = Decimal("0.24")) -> tuple[Decimal, Decimal, Decimal]:
        """Υπολογισμός Καθαρής Αξίας, ΦΠΑ 24% (ROUND_HALF_UP) και Τελικού Συνόλου."""
        net = round_money(self.labor_subtotal() + self.parts_subtotal())
        vat = round_money(net * Decimal(str(vat_rate)))
        grand = round_money(net + vat)
        self.net_total = net
        self.vat_amount = vat
        self.grand_total = grand
        return net, vat, grand


class WorkOrderPart(Base):
    __tablename__ = "work_order_parts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    work_order_id: Mapped[int] = mapped_column(ForeignKey("work_orders.id"), nullable=False, index=True)
    spare_part_id: Mapped[int] = mapped_column(ForeignKey("spare_parts.id"), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    unit_price_snapshot: Mapped[Decimal] = mapped_column(ExactDecimal(2), nullable=False)

    work_order: Mapped["WorkOrder"] = relationship(back_populates="parts")
    spare_part: Mapped["SparePart"] = relationship(back_populates="work_order_parts")

    def line_total(self) -> Decimal:
        return round_money(Decimal(self.quantity) * Decimal(str(self.unit_price_snapshot)))


class Photo(Base):
    __tablename__ = "photos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    work_order_id: Mapped[int] = mapped_column(ForeignKey("work_orders.id"), nullable=False, index=True)
    file_path: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(String(20), nullable=False)
    caption: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, nullable=False)

    work_order: Mapped["WorkOrder"] = relationship(back_populates="photos")
