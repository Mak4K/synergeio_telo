"""Υπηρεσία πολυκριτηριακής αναζήτησης καρτελών και δελτίων (Π8.1, Π8.2, ΟΘ-08)."""
from __future__ import annotations

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import joinedload

from database import SessionLocal
from models import (
    Customer,
    User,
    Vehicle,
    WorkOrder,
    WorkOrderPart,
)


def _match(haystack: str | None, needle: str) -> bool:
    if not needle:
        return True
    return needle.casefold() in (haystack or "").casefold()


def search_records(
    plate: str = "",
    vin: str = "",
    customer: str = "",
    brand: str = "",
    model: str = "",
    task: str = "",
    part: str = "",
    mechanic: str = "",
    date_from: date | None = None,
    date_to: date | None = None,
    allow_empty: bool = False,
) -> list[dict]:
    """Εκτελεί συνδυαστική αναζήτηση (AND) σε οχήματα, πελάτες και δελτία εργασίας."""
    plate_c = (plate or "").strip()
    vin_c = (vin or "").strip()
    cust_c = (customer or "").strip()
    brand_c = (brand or "").strip()
    model_c = (model or "").strip()
    task_c = (task or "").strip()
    part_c = (part or "").strip()
    mech_c = (mechanic or "").strip()

    has_any = any([plate_c, vin_c, cust_c, brand_c, model_c, task_c, part_c, mech_c, date_from, date_to])
    if not allow_empty and not has_any:
        raise ValueError("Συμπληρώστε τουλάχιστον ένα κριτήριο αναζήτησης.")
    if date_from and date_to and date_from > date_to:
        raise ValueError("Η ημερομηνία «Από» δεν μπορεί να είναι μεταγενέστερη της «Έως».")

    with SessionLocal() as session:
        stmt = (
            select(WorkOrder)
            .join(Vehicle)
            .join(Customer)
            .options(
                joinedload(WorkOrder.vehicle).joinedload(Vehicle.customer),
                joinedload(WorkOrder.mechanic),
                joinedload(WorkOrder.parts).joinedload(WorkOrderPart.spare_part),
            )
            .order_by(WorkOrder.entry_date.desc(), WorkOrder.id.desc())
        )
        orders = list(session.scalars(stmt).unique().all())

    results: list[dict] = []
    for wo in orders:
        v = wo.vehicle
        c = v.customer
        m = wo.mechanic

        if not _match(v.plate_number, plate_c):
            continue
        if not _match(v.vin, vin_c):
            continue
        if cust_c and not (_match(c.full_name, cust_c) or _match(c.afm, cust_c)):
            continue
        if not _match(v.brand, brand_c):
            continue
        if not _match(v.model, model_c):
            continue
        if task_c and not (
            _match(wo.complaint, task_c)
            or _match(wo.diagnosis, task_c)
            or _match(wo.tasks, task_c)
        ):
            continue
        if part_c:
            part_hit = any(
                _match(wp.spare_part.code, part_c) or _match(wp.spare_part.description, part_c)
                for wp in wo.parts
            )
            if not part_hit:
                continue
        if mech_c:
            mech_hit = m is not None and (_match(m.full_name, mech_c) or _match(m.username, mech_c))
            if not mech_hit:
                continue
        if date_from and wo.entry_date < date_from:
            continue
        if date_to and wo.entry_date > date_to:
            continue

        results.append(
            {
                "work_order_id": wo.id,
                "vehicle_id": v.id,
                "customer_id": c.id,
                "plate_number": v.plate_number,
                "vin": v.vin,
                "customer_name": c.full_name,
                "customer_afm": c.afm,
                "brand_model": f"{v.brand} {v.model}",
                "entry_date": wo.entry_date,
                "exit_date": wo.exit_date,
                "odometer_km": wo.odometer_km,
                "mechanic_name": m.full_name if m else "—",
                "grand_total": wo.grand_total,
                "status_label": wo.status_label,
                "status": wo.status,
            }
        )

    # Αν δεν υπάρχουν κριτήρια δελτίου (εργασία/ανταλλακτικό/μηχανικός/ημερομηνίες),
    # συμπεριλαμβάνουμε και οχήματα χωρίς κανένα δελτίο ώστε να μη χάνονται από την αναζήτηση.
    if not any([task_c, part_c, mech_c, date_from, date_to]):
        seen_vehicle_ids = {r["vehicle_id"] for r in results}
        with SessionLocal() as session:
            all_vehicles = list(
                session.scalars(select(Vehicle).options(joinedload(Vehicle.customer))).unique().all()
            )
        for v in all_vehicles:
            if v.id in seen_vehicle_ids:
                continue
            c = v.customer
            if not _match(v.plate_number, plate_c):
                continue
            if not _match(v.vin, vin_c):
                continue
            if cust_c and not (_match(c.full_name, cust_c) or _match(c.afm, cust_c)):
                continue
            if not _match(v.brand, brand_c):
                continue
            if not _match(v.model, model_c):
                continue
            results.append(
                {
                    "work_order_id": None,
                    "vehicle_id": v.id,
                    "customer_id": c.id,
                    "plate_number": v.plate_number,
                    "vin": v.vin,
                    "customer_name": c.full_name,
                    "customer_afm": c.afm,
                    "brand_model": f"{v.brand} {v.model}",
                    "entry_date": None,
                    "exit_date": None,
                    "odometer_km": None,
                    "mechanic_name": "—",
                    "grand_total": None,
                    "status_label": "Χωρίς δελτίο",
                    "status": "NONE",
                }
            )
    return results
