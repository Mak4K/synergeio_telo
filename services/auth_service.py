"""Υπηρεσία αυθεντικοποίησης (bcrypt), ελέγχου δικαιωμάτων (RBAC) και ρυθμίσεων (Π10.1–Π10.3)."""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal, InvalidOperation

from sqlalchemy import func, or_, select

from database import SessionLocal
from models import Role, ROLE_LABELS, ShopSettings, User, round_money


def require_role(user: User, allowed_roles: set[str] | list[str] | tuple[str, ...]) -> None:
    """Ελέγχει αν ο χρήστης διαθέτει επιτρεπόμενο ρόλο (ΜΛ4.1)."""
    if user is None or user.role not in allowed_roles:
        allowed_txt = ", ".join(ROLE_LABELS.get(r, r) for r in allowed_roles)
        raise PermissionError(
            f"Δεν έχετε δικαίωμα για αυτή την ενέργεια. Απαιτείται ρόλος: {allowed_txt}."
        )


def authenticate(username: str, password: str) -> User:
    """Επαλήθευση στοιχείων σύνδεσης με bcrypt hash (Π10.1, UC-1)."""
    uname = (username or "").strip()
    pwd = password or ""
    if not uname or not pwd:
        raise ValueError("Συμπληρώστε όνομα χρήστη και κωδικό πρόσβασης.")

    with SessionLocal() as session:
        user = session.scalar(select(User).where(User.username == uname))
        if user is None:
            raise ValueError("Λανθασμένο όνομα χρήστη ή κωδικός πρόσβασης.")
        if not user.active:
            raise ValueError("Ο λογαριασμός χρήστη είναι απενεργοποιημένος.")
        if not user.verify_password(pwd):
            raise ValueError("Λανθασμένο όνομα χρήστη ή κωδικός πρόσβασης.")
        user.last_login = datetime.now()
        session.commit()
        session.refresh(user)
        return user


def list_users(current_user: User, search: str = "") -> list[User]:
    require_role(current_user, (Role.OWNER.value,))
    with SessionLocal() as session:
        stmt = select(User).order_by(User.id.asc())
        term = (search or "").strip()
        if term:
            like = f"%{term}%"
            stmt = stmt.where(
                or_(
                    User.full_name.ilike(like),
                    User.username.ilike(like),
                    User.role.ilike(like),
                )
            )
        return list(session.scalars(stmt).all())


def list_mechanics() -> list[User]:
    """Επιστρέφει όλους τους ενεργούς μηχανικούς (και ιδιοκτήτες για ανάθεση εργασίας)."""
    with SessionLocal() as session:
        stmt = (
            select(User)
            .where(User.active.is_(True), User.role.in_([Role.MECHANIC.value, Role.OWNER.value]))
            .order_by(User.role.desc(), User.full_name.asc())
        )
        return list(session.scalars(stmt).all())


def _validate_user_fields(full_name: str, username: str, role: str, password: str | None, require_password: bool) -> None:
    if not (3 <= len(full_name) <= 80):
        raise ValueError("Το ονοματεπώνυμο πρέπει να έχει 3–80 χαρακτήρες.")
    if not (8 <= len(username) <= 25):
        raise ValueError("Το όνομα χρήστη πρέπει να έχει 8–25 χαρακτήρες.")
    if role not in {r.value for r in Role}:
        raise ValueError("Μη έγκυρος ρόλος χρήστη.")
    if require_password or (password is not None and password != ""):
        pwd = password or ""
        if not (8 <= len(pwd) <= 25):
            raise ValueError("Ο κωδικός πρόσβασης πρέπει να έχει 8–25 χαρακτήρες.")


def create_user(
    current_user: User,
    full_name: str,
    username: str,
    password: str,
    role: str,
    active: bool = True,
) -> User:
    require_role(current_user, (Role.OWNER.value,))
    fname = (full_name or "").strip()
    uname = (username or "").strip()
    _validate_user_fields(fname, uname, role, password, require_password=True)

    with SessionLocal() as session:
        exists = session.scalar(select(User.id).where(User.username == uname))
        if exists:
            raise ValueError(f"Το όνομα χρήστη «{uname}» υπάρχει ήδη.")
        user = User(full_name=fname, username=uname, role=role, active=bool(active))
        user.set_password(password)
        session.add(user)
        session.commit()
        session.refresh(user)
        return user


def update_user(
    current_user: User,
    user_id: int,
    full_name: str,
    username: str,
    role: str,
    active: bool,
    new_password: str | None = None,
) -> User:
    require_role(current_user, (Role.OWNER.value,))
    fname = (full_name or "").strip()
    uname = (username or "").strip()
    _validate_user_fields(fname, uname, role, new_password, require_password=False)

    with SessionLocal() as session:
        user = session.get(User, user_id)
        if user is None:
            raise ValueError("Ο χρήστης δεν βρέθηκε.")
        dup = session.scalar(
            select(User.id).where(User.username == uname, User.id != user_id)
        )
        if dup:
            raise ValueError(f"Το όνομα χρήστη «{uname}» χρησιμοποιείται ήδη.")

        # Π10.2: Δεν επιτρέπεται απενεργοποίηση/υποβάθμιση του μοναδικού ενεργού Ιδιοκτήτη.
        was_active_owner = user.role == Role.OWNER.value and user.active
        will_be_active_owner = role == Role.OWNER.value and bool(active)
        if was_active_owner and not will_be_active_owner:
            owner_count = session.scalar(
                select(func.count(User.id)).where(
                    User.role == Role.OWNER.value,
                    User.active.is_(True),
                )
            )
            if (owner_count or 0) <= 1:
                raise ValueError("Δεν επιτρέπεται η απενεργοποίηση του μοναδικού ενεργού Ιδιοκτήτη.")

        user.full_name = fname
        user.username = uname
        user.role = role
        user.active = bool(active)
        if new_password:
            user.set_password(new_password)
        session.commit()
        session.refresh(user)
        return user


def get_settings() -> ShopSettings:
    with SessionLocal() as session:
        settings = session.scalar(select(ShopSettings).order_by(ShopSettings.id.asc()))
        if settings is None:
            settings = ShopSettings()
            session.add(settings)
            session.commit()
            session.refresh(settings)
        return settings


def update_settings(
    current_user: User,
    hourly_rate: Decimal | str | float,
    shop_name: str | None = None,
    phone: str | None = None,
    address: str | None = None,
    afm: str | None = None,
    smtp_host: str | None = None,
    smtp_port: int | None = None,
    smtp_user: str | None = None,
) -> ShopSettings:
    """Ενημέρωση ωριαίας χρέωσης και ρυθμίσεων συνεργείου (μόνο Ιδιοκτήτης - Π10.3)."""
    require_role(current_user, (Role.OWNER.value,))
    raw = str(hourly_rate).strip().replace(",", ".")
    try:
        rate_dec = round_money(Decimal(raw))
    except (InvalidOperation, ValueError):
        raise ValueError("Μη έγκυρη αριθμητική τιμή για την ωριαία χρέωση.")

    with SessionLocal() as session:
        settings = session.scalar(select(ShopSettings).order_by(ShopSettings.id.asc()))
        if settings is None:
            settings = ShopSettings()
            session.add(settings)
        settings.update_hourly_rate(rate_dec)
        if shop_name is not None and shop_name.strip():
            settings.shop_name = shop_name.strip()[:120]
        if phone is not None:
            settings.phone = phone.strip()[:30]
        if address is not None:
            settings.address = address.strip()[:150]
        if afm is not None:
            settings.afm = afm.strip()[:9]
        if smtp_host is not None:
            settings.smtp_host = smtp_host.strip()[:120]
        if smtp_port is not None:
            settings.smtp_port = int(smtp_port)
        if smtp_user is not None:
            settings.smtp_user = smtp_user.strip()[:120]
        session.commit()
        session.refresh(settings)
        return settings
