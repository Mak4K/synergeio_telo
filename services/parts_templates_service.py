"""Υπηρεσία διαχείρισης ανταλλακτικών και προτύπων εργασιών (Π6.1, Π7.1)."""
from __future__ import annotations

from decimal import Decimal, InvalidOperation

from sqlalchemy import func, or_, select
from sqlalchemy.orm import joinedload

from database import SessionLocal
from models import (
    Role,
    ServiceTemplate,
    SparePart,
    TemplatePart,
    User,
    WorkOrderPart,
    round_money,
)
from .auth_service import require_role


def _parse_positive_price(value: Decimal | str | float) -> Decimal:
    raw = str(value).strip().replace(",", ".")
    try:
        d = round_money(Decimal(raw))
    except (InvalidOperation, ValueError):
        raise ValueError("Μη έγκυρη τιμή μονάδας.")
    if d <= Decimal("0.00"):
        raise ValueError("Η τιμή μονάδας πρέπει να είναι μεγαλύτερη από 0,00 €.")
    return d


def _validate_part_fields(code: str, description: str, manufacturer: str, compatible_models: str, unit_price) -> tuple[str, str, str, str, Decimal]:
    c = (code or "").strip().upper()
    desc = (description or "").strip()
    mfg = (manufacturer or "").strip()
    compat = (compatible_models or "").strip()
    if not (2 <= len(c) <= 40):
        raise ValueError("Ο κωδικός ανταλλακτικού πρέπει να έχει 2–40 χαρακτήρες.")
    if not (3 <= len(desc) <= 150):
        raise ValueError("Η περιγραφή πρέπει να έχει 3–150 χαρακτήρες.")
    if not (2 <= len(mfg) <= 60):
        raise ValueError("Ο κατασκευαστής πρέπει να έχει 2–60 χαρακτήρες.")
    if len(compat) > 250:
        raise ValueError("Τα συμβατά μοντέλα δεν μπορούν να υπερβαίνουν τους 250 χαρακτήρες.")
    price = _parse_positive_price(unit_price)
    return c, desc, mfg, compat, price


def list_parts(search: str = "") -> list[SparePart]:
    with SessionLocal() as session:
        stmt = select(SparePart).order_by(SparePart.code.asc())
        term = (search or "").strip()
        if term:
            like = f"%{term}%"
            stmt = stmt.where(
                or_(
                    SparePart.code.ilike(like),
                    SparePart.description.ilike(like),
                    SparePart.manufacturer.ilike(like),
                    SparePart.compatible_models.ilike(like),
                )
            )
        return list(session.scalars(stmt).all())


def create_part(
    current_user: User,
    code: str,
    description: str,
    manufacturer: str,
    compatible_models: str,
    unit_price: Decimal | str | float,
) -> SparePart:
    require_role(current_user, (Role.OWNER.value, Role.RECEPTION.value))
    c, desc, mfg, compat, price = _validate_part_fields(
        code, description, manufacturer, compatible_models, unit_price
    )
    with SessionLocal() as session:
        if session.scalar(select(SparePart.id).where(SparePart.code == c)):
            raise ValueError(f"Υπάρχει ήδη ανταλλακτικό με κωδικό «{c}».")
        part = SparePart(
            code=c,
            description=desc,
            manufacturer=mfg,
            compatible_models=compat,
            unit_price=price,
        )
        session.add(part)
        session.commit()
        session.refresh(part)
        return part


def update_part(
    current_user: User,
    part_id: int,
    code: str,
    description: str,
    manufacturer: str,
    compatible_models: str,
    unit_price: Decimal | str | float,
) -> SparePart:
    require_role(current_user, (Role.OWNER.value, Role.RECEPTION.value))
    c, desc, mfg, compat, price = _validate_part_fields(
        code, description, manufacturer, compatible_models, unit_price
    )
    with SessionLocal() as session:
        part = session.get(SparePart, part_id)
        if part is None:
            raise ValueError("Το ανταλλακτικό δεν βρέθηκε.")
        if session.scalar(select(SparePart.id).where(SparePart.code == c, SparePart.id != part_id)):
            raise ValueError(f"Ο κωδικός «{c}» χρησιμοποιείται ήδη.")
        part.code = c
        part.description = desc
        part.manufacturer = mfg
        part.compatible_models = compat
        part.unit_price = price
        session.commit()
        session.refresh(part)
        return part


def delete_part(current_user: User, part_id: int) -> None:
    require_role(current_user, (Role.OWNER.value, Role.RECEPTION.value))
    with SessionLocal() as session:
        part = session.get(SparePart, part_id)
        if part is None:
            raise ValueError("Το ανταλλακτικό δεν βρέθηκε.")
        used_wo = session.scalar(select(func.count(WorkOrderPart.id)).where(WorkOrderPart.spare_part_id == part_id))
        if (used_wo or 0) > 0:
            raise ValueError("Δεν μπορεί να διαγραφεί: χρησιμοποιείται ήδη σε δελτία εργασίας.")
        used_tpl = session.scalar(select(func.count(TemplatePart.id)).where(TemplatePart.spare_part_id == part_id))
        if (used_tpl or 0) > 0:
            raise ValueError("Δεν μπορεί να διαγραφεί: χρησιμοποιείται ήδη σε πρότυπα εργασιών.")
        session.delete(part)
        session.commit()


def list_templates(search: str = "") -> list[ServiceTemplate]:
    with SessionLocal() as session:
        stmt = (
            select(ServiceTemplate)
            .options(joinedload(ServiceTemplate.parts).joinedload(TemplatePart.spare_part))
            .order_by(ServiceTemplate.name.asc())
        )
        term = (search or "").strip()
        if term:
            like = f"%{term}%"
            stmt = stmt.where(
                or_(
                    ServiceTemplate.name.ilike(like),
                    ServiceTemplate.tasks_description.ilike(like),
                )
            )
        return list(session.scalars(stmt).unique().all())


def get_template(template_id: int) -> ServiceTemplate | None:
    with SessionLocal() as session:
        stmt = (
            select(ServiceTemplate)
            .options(joinedload(ServiceTemplate.parts).joinedload(TemplatePart.spare_part))
            .where(ServiceTemplate.id == template_id)
        )
        return session.scalars(stmt).unique().first()


def _validate_template_fields(name: str, tasks_description: str, estimated_hours) -> tuple[str, str, Decimal]:
    nm = (name or "").strip()
    tasks = (tasks_description or "").strip()
    if not (3 <= len(nm) <= 100):
        raise ValueError("Το όνομα προτύπου πρέπει να έχει 3–100 χαρακτήρες.")
    if len(tasks) < 3:
        raise ValueError("Συμπληρώστε τουλάχιστον μία εργασία στην περιγραφή προτύπου.")
    try:
        hrs = round_money(Decimal(str(estimated_hours).strip().replace(",", ".")))
    except (InvalidOperation, ValueError):
        raise ValueError("Μη έγκυρες προτεινόμενες ώρες.")
    if not (Decimal("0.25") <= hrs <= Decimal("100.00")):
        raise ValueError("Οι προτεινόμενες ώρες πρέπει να είναι 0,25–100,00.")
    return nm, tasks, hrs


def create_template(
    current_user: User,
    name: str,
    tasks_description: str,
    estimated_hours: Decimal | str | float,
    parts: list[tuple[int, int]] | None = None,
) -> ServiceTemplate:
    require_role(current_user, (Role.OWNER.value, Role.MECHANIC.value))
    nm, tasks, hrs = _validate_template_fields(name, tasks_description, estimated_hours)

    with SessionLocal() as session:
        if session.scalar(select(ServiceTemplate.id).where(ServiceTemplate.name == nm)):
            raise ValueError(f"Υπάρχει ήδη πρότυπο με όνομα «{nm}».")
        tpl = ServiceTemplate(name=nm, tasks_description=tasks, estimated_hours=hrs)
        for part_id, qty in (parts or []):
            if qty < 1:
                raise ValueError("Η ποσότητα ανταλλακτικού πρέπει να είναι >= 1.")
            if session.get(SparePart, part_id) is None:
                raise ValueError("Επιλεγμένο ανταλλακτικό δεν υπάρχει στον κατάλογο.")
            tpl.parts.append(TemplatePart(spare_part_id=part_id, quantity=int(qty)))
        session.add(tpl)
        session.commit()
        session.refresh(tpl)
        return tpl


def update_template(
    current_user: User,
    template_id: int,
    name: str,
    tasks_description: str,
    estimated_hours: Decimal | str | float,
    parts: list[tuple[int, int]] | None = None,
) -> ServiceTemplate:
    require_role(current_user, (Role.OWNER.value, Role.MECHANIC.value))
    nm, tasks, hrs = _validate_template_fields(name, tasks_description, estimated_hours)

    with SessionLocal() as session:
        tpl = session.scalars(
            select(ServiceTemplate)
            .options(joinedload(ServiceTemplate.parts))
            .where(ServiceTemplate.id == template_id)
        ).unique().first()
        if tpl is None:
            raise ValueError("Το πρότυπο εργασιών δεν βρέθηκε.")
        if session.scalar(select(ServiceTemplate.id).where(ServiceTemplate.name == nm, ServiceTemplate.id != template_id)):
            raise ValueError(f"Το όνομα προτύπου «{nm}» χρησιμοποιείται ήδη.")
        tpl.name = nm
        tpl.tasks_description = tasks
        tpl.estimated_hours = hrs
        if parts is not None:
            tpl.parts.clear()
            session.flush()
            for part_id, qty in parts:
                if qty < 1:
                    raise ValueError("Η ποσότητα ανταλλακτικού πρέπει να είναι >= 1.")
                if session.get(SparePart, part_id) is None:
                    raise ValueError("Επιλεγμένο ανταλλακτικό δεν υπάρχει στον κατάλογο.")
                tpl.parts.append(TemplatePart(spare_part_id=part_id, quantity=int(qty)))
        session.commit()
        session.refresh(tpl)
        return tpl


def delete_template(current_user: User, template_id: int) -> None:
    require_role(current_user, (Role.OWNER.value, Role.MECHANIC.value))
    with SessionLocal() as session:
        tpl = session.get(ServiceTemplate, template_id)
        if tpl is None:
            raise ValueError("Το πρότυπο εργασιών δεν βρέθηκε.")
        session.delete(tpl)
        session.commit()
