"""Αρχικοποίηση βάσης δεδομένων SQLite (demo.db) και εισαγωγή demo δεδομένων (seed).

Εκτελείται αυτόματα από το main.py αν δεν υπάρχει το demo.db,
ή χειροκίνητα με: python init_db.py
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import select

from database import Base, DB_PATH, SessionLocal, engine, ensure_directories
from models import (
    Customer,
    NoteStatus,
    Role,
    ServiceTemplate,
    ShopSettings,
    SparePart,
    TemplatePart,
    User,
    Vehicle,
    VehicleNote,
    WorkOrder,
    WorkOrderPart,
    WorkOrderStatus,
)


def init_database(seed_if_empty: bool = True) -> bool:
    """Δημιουργεί τους πίνακες και εισάγει demo δεδομένα αν η βάση είναι κενή.

    Επιστρέφει True αν έγινε αρχικό seed, αλλιώς False.
    """
    ensure_directories()
    Base.metadata.create_all(bind=engine)

    if not seed_if_empty:
        return False

    with SessionLocal() as session:
        existing_user = session.scalar(select(User.id).limit(1))
        if existing_user is not None:
            return False

        # 1. Ρυθμίσεις συνεργείου
        settings = ShopSettings(
            shop_name="Συνεργείο Αυτοκινήτων M&M Auto Service",
            hourly_rate=Decimal("40.00"),
            vat_rate=Decimal("0.24"),
            smtp_host="smtp.demo.local (προσομοίωση)",
            smtp_port=587,
            smtp_user="info@mm-autoservice.gr",
            phone="2510-223344",
            address="Λεωφ. Δημοκρατίας 45, Καβάλα",
            afm="099988877",
        )
        session.add(settings)

        # 2. Λογαριασμοί δοκιμής (bcrypt hashing)
        owner = User(
            full_name="Μάλαμας Χρήστος",
            username="owner_admin",
            role=Role.OWNER.value,
            active=True,
        )
        owner.set_password("OwnerPass123!")

        reception = User(
            full_name="Μαρία Ιωάννου",
            username="reception01",
            role=Role.RECEPTION.value,
            active=True,
        )
        reception.set_password("RecepPass123!")

        mechanic = User(
            full_name="Φραντζεσκάκης Μάριος",
            username="mechanic01",
            role=Role.MECHANIC.value,
            active=True,
        )
        mechanic.set_password("MechPass123!")

        session.add_all([owner, reception, mechanic])
        session.flush()

        # 3. Πελάτες (3)
        c1 = Customer(
            full_name="Γεώργιος Παπαδόπουλος",
            afm="123456789",
            phone="6971234567",
            email="g.papadopoulos@example.gr",
            address="Ομονοίας 18, Καβάλα",
        )
        c2 = Customer(
            full_name="Ελένη Νικολάου",
            afm="987654321",
            phone="6949876543",
            email="e.nikolaou@example.gr",
            address="Βενιζέλου 52, Καβάλα",
        )
        c3 = Customer(
            full_name="Αφοί Κωνσταντίνου Ο.Ε.",
            afm="456789123",
            phone="2510445566",
            email="info@konstantinou.gr",
            address="Εθν. Αντιστάσεως 9, Ξάνθη",
        )
        session.add_all([c1, c2, c3])
        session.flush()

        # 4. Οχήματα (4)
        v1 = Vehicle(
            customer_id=c1.id,
            plate_number="ΚΒΑ4512",
            vin="SB1Z93BE00E123456",
            brand="Toyota",
            model="Corolla",
            first_reg_date=date(2019, 4, 15),
            fuel_type="Βενζίνη",
            engine_cc=1598,
        )
        v2 = Vehicle(
            customer_id=c1.id,
            plate_number="ΚΒΒ7823",
            vin="WVWZZZ1KZAW987654",
            brand="Volkswagen",
            model="Golf",
            first_reg_date=date(2017, 9, 20),
            fuel_type="Πετρέλαιο",
            engine_cc=1598,
        )
        v3 = Vehicle(
            customer_id=c2.id,
            plate_number="ΕΒΧ3301",
            vin="VF1RFE00X61234567",
            brand="Renault",
            model="Clio",
            first_reg_date=date(2021, 2, 10),
            fuel_type="Υβριδικό",
            engine_cc=1598,
        )
        v4 = Vehicle(
            customer_id=c3.id,
            plate_number="ΧΑΗ9045",
            vin="WBA3A5C50DF654321",
            brand="BMW",
            model="320d",
            first_reg_date=date(2018, 6, 5),
            fuel_type="Πετρέλαιο",
            engine_cc=1995,
        )
        session.add_all([v1, v2, v3, v4])
        session.flush()

        # Δείγματα σημειώσεων οχήματος (Προσωρινή & Οριστική)
        note_draft = VehicleNote(
            vehicle_id=v1.id,
            author_id=mechanic.id,
            text="Μικρή γρατζουνιά στον πίσω δεξί προφυλακτήρα — να ενημερωθεί ο πελάτης.",
            status=NoteStatus.DRAFT.value,
            created_at=datetime.now() - timedelta(days=1),
        )
        note_final = VehicleNote(
            vehicle_id=v1.id,
            author_id=owner.id,
            text="Ο έλεγχος ανάρτησης ολοκληρώθηκε. Επόμενος έλεγχος στα 95.000 km.",
            status=NoteStatus.FINAL.value,
            created_at=datetime.now() - timedelta(days=34),
        )
        session.add_all([note_draft, note_final])

        # 5. Ανταλλακτικά (5)
        p1 = SparePart(
            code="OIL-5W30-4L",
            description="Λάδι κινητήρα 5W-30 συνθετικό (4L)",
            manufacturer="Castrol",
            compatible_models="Toyota Corolla, VW Golf, Renault Clio, BMW 320d",
            unit_price=Decimal("45.00"),
        )
        p2 = SparePart(
            code="FLT-OIL-01",
            description="Φίλτρο λαδιού",
            manufacturer="Bosch",
            compatible_models="Toyota Corolla, VW Golf",
            unit_price=Decimal("12.50"),
        )
        p3 = SparePart(
            code="FLT-AIR-02",
            description="Φίλτρο αέρα κινητήρα",
            manufacturer="Mann-Filter",
            compatible_models="Toyota Corolla, VW Golf, Renault Clio",
            unit_price=Decimal("18.00"),
        )
        p4 = SparePart(
            code="FLT-CAB-03",
            description="Φίλτρο καμπίνας ενεργού άνθρακα",
            manufacturer="Mahle",
            compatible_models="Toyota Corolla, VW Golf, BMW 320d",
            unit_price=Decimal("22.50"),
        )
        p5 = SparePart(
            code="BRK-PAD-04",
            description="Σετ τακάκια φρένων εμπρός",
            manufacturer="Brembo",
            compatible_models="VW Golf, BMW 320d",
            unit_price=Decimal("58.00"),
        )
        session.add_all([p1, p2, p3, p4, p5])
        session.flush()

        # 6. Πρότυπα Service (2)
        tpl1 = ServiceTemplate(
            name="Μικρό Service",
            tasks_description=(
                "- Αλλαγή λαδιών κινητήρα\n"
                "- Αντικατάσταση φίλτρου λαδιού\n"
                "- Έλεγχος στάθμης υγρών & πίεσης ελαστικών"
            ),
            estimated_hours=Decimal("1.50"),
            parts=[
                TemplatePart(spare_part_id=p1.id, quantity=1),
                TemplatePart(spare_part_id=p2.id, quantity=1),
            ],
        )
        tpl2 = ServiceTemplate(
            name="Μεγάλο Service",
            tasks_description=(
                "- Αλλαγή λαδιών κινητήρα\n"
                "- Αντικατάσταση φίλτρου λαδιού, αέρα & καμπίνας\n"
                "- Έλεγχος φρένων, ιμάντων & ανάρτησης\n"
                "- Διαγνωστικός έλεγχος εγκεφάλου (OBD)"
            ),
            estimated_hours=Decimal("3.00"),
            parts=[
                TemplatePart(spare_part_id=p1.id, quantity=1),
                TemplatePart(spare_part_id=p2.id, quantity=1),
                TemplatePart(spare_part_id=p3.id, quantity=1),
                TemplatePart(spare_part_id=p4.id, quantity=1),
            ],
        )
        session.add_all([tpl1, tpl2])
        session.flush()

        # 7. Δελτία Εργασίας (3: 1 κλειστό, 2 εκκρεμή)
        today = date.today()

        wo1 = WorkOrder(
            vehicle_id=v1.id,
            mechanic_id=mechanic.id,
            entry_date=today - timedelta(days=35),
            exit_date=today - timedelta(days=34),
            odometer_km=80000,
            odometer_justification="",
            complaint="Προγραμματισμένο μικρό service και έλεγχος φώτων.",
            diagnosis="Όλα τα συστήματα λειτουργούν φυσιολογικά. Ελαφρά φθορά στους υαλοκαθαριστήρες.",
            tasks="Αλλαγή λαδιών & φίλτρου λαδιού, έλεγχος φώτων & ελαστικών.",
            labor_hours=Decimal("1.50"),
            applied_hourly_rate=Decimal("40.00"),
            status=WorkOrderStatus.CLOSED.value,
            receipt_type="Απόδειξη",
            receipt_number="ΑΠΥ-0001",
            parts=[
                WorkOrderPart(spare_part_id=p1.id, quantity=1, unit_price_snapshot=p1.unit_price),
                WorkOrderPart(spare_part_id=p2.id, quantity=1, unit_price_snapshot=p2.unit_price),
            ],
        )
        wo1.calculate_totals(Decimal("0.24"))

        wo2 = WorkOrder(
            vehicle_id=v1.id,
            mechanic_id=mechanic.id,
            entry_date=today,
            odometer_km=82450,
            odometer_justification="",
            complaint="Θόρυβος κατά το φρενάρισμα και αίτημα για έλεγχο φίλτρου καμπίνας.",
            diagnosis="",
            tasks="",
            labor_hours=Decimal("0.00"),
            applied_hourly_rate=Decimal("40.00"),
            status=WorkOrderStatus.PENDING.value,
        )
        wo2.calculate_totals(Decimal("0.24"))

        wo3 = WorkOrder(
            vehicle_id=v2.id,
            mechanic_id=mechanic.id,
            entry_date=today,
            odometer_km=115200,
            odometer_justification="",
            complaint="Ανάβει προειδοποιητική ένδειξη service και φθορά τακακιών εμπρός.",
            diagnosis="Απαιτείται αντικατάσταση σετ εμπρός τακακιών φρένων.",
            tasks="Αντικατάσταση τακακιών εμπρός και έλεγχος δισκοπλακών.",
            labor_hours=Decimal("1.00"),
            applied_hourly_rate=Decimal("40.00"),
            status=WorkOrderStatus.PENDING.value,
            parts=[
                WorkOrderPart(spare_part_id=p5.id, quantity=1, unit_price_snapshot=p5.unit_price),
            ],
        )
        wo3.calculate_totals(Decimal("0.24"))

        session.add_all([wo1, wo2, wo3])
        session.commit()

    return True


if __name__ == "__main__":
    created = init_database(seed_if_empty=True)
    if created:
        print(f"Η βάση δεδομένων δημιουργήθηκε και γεμίστηκε με demo δεδομένα: {DB_PATH}")
    else:
        print(f"Η βάση δεδομένων υπάρχει ήδη: {DB_PATH}")
