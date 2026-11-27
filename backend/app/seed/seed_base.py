"""Idempotent base seed for roles, dev users, markets, and languages."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models.product import Language, Market
from app.models.user import Role, User
from app.services.rules.rule_store import rule_store

DEV_PASSWORD = "LabelGuard2026!"

ROLES = [
    ("Admin", "Full system access including rules, users, and audit verification"),
    ("Reviewer", "Review findings, run validations, approve/reject/escalate label versions"),
    ("Viewer", "Read-only access to findings, reports, and audit logs"),
]

DEV_USERS = [
    ("Asha Rao (Admin)", "admin@labelguard.dev", "Admin"),
    ("Maya Chen (Reviewer)", "reviewer@labelguard.dev", "Reviewer"),
    ("Rohan Verma (Viewer)", "viewer@labelguard.dev", "Viewer"),
]

MARKETS = [
    ("US", "United States", "FDA 21 CFR Part 801 / UDI", ["en"]),
    ("EU", "European Union", "EU MDR 2017/745", ["en", "de", "fr", "es"]),
    ("IN", "India", "CDSCO Medical Devices Rules", ["en", "hi"]),
    ("UK", "United Kingdom", "UK MDR 2002 (UKCA)", ["en"]),
]

LANGUAGES = [
    ("en", "English"),
    ("de", "German"),
    ("fr", "French"),
    ("es", "Spanish"),
    ("hi", "Hindi"),
]


def seed_base(db: Session) -> dict[str, int]:
    role_map: dict[str, Role] = {}
    roles_created = 0
    for name, desc in ROLES:
        role = db.scalar(select(Role).where(Role.name == name))
        if not role:
            role = Role(name=name, description=desc)
            db.add(role)
            db.flush()
            roles_created += 1
        role_map[name] = role

    users_created = 0
    for name, email, role_name in DEV_USERS:
        user = db.scalar(select(User).where(User.email == email))
        if not user:
            user = User(
                name=name,
                email=email,
                password_hash=hash_password(DEV_PASSWORD),
                role_id=role_map[role_name].id,
                is_active=True,
            )
            db.add(user)
            users_created += 1

    markets_created = 0
    for code, name, reg_set, req_langs in MARKETS:
        market = db.scalar(select(Market).where(Market.code == code))
        if not market:
            market = Market(
                code=code,
                name=name,
                regulation_set=reg_set,
                required_languages=req_langs,
            )
            db.add(market)
            markets_created += 1

    languages_created = 0
    for code, name in LANGUAGES:
        lang = db.scalar(select(Language).where(Language.code == code))
        if not lang:
            lang = Language(code=code, name=name)
            db.add(lang)
            languages_created += 1

    db.commit()
    rules_synced = rule_store.sync_directory_to_db(db)
    return {
        "roles_created": roles_created,
        "users_created": users_created,
        "markets_created": markets_created,
        "languages_created": languages_created,
        "rules_synced": rules_synced,
    }


if __name__ == "__main__":
    with SessionLocal() as session:
        summary = seed_base(session)
        print("Base seed complete:", summary)
