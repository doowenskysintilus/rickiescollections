"""Operator commands: seed roles and create the first administrator."""

import click
from flask import Flask
from sqlalchemy import select
from sqlalchemy.orm import Session
from werkzeug.security import generate_password_hash

from app.infrastructure.persistence.models.catalog import Category
from app.infrastructure.persistence.models.identity import Permission, Role, User
from app.infrastructure.persistence.models.suppliers import Supplier, SupplierReturnPolicy

PERMISSIONS = {
    "catalog.write": "Create and edit brands, categories and products",
    "catalog.publish": "Publish and archive products",
    "brands.authorize": "Verify third-party brand authorizations",
    "suppliers.manage": "Manage suppliers and offers",
    "suppliers.credentials": "Set supplier API credentials",
    "pricing.manage": "Manage exchange rates and pricing",
    "users.manage": "Manage accounts and roles",
    "sellers.manage": "Manage sellers and the commission rate",
    "orders.manage": "Follow supplier orders and decide returns",
    "quality.verify": "Review jewelry quality evidence",
}
ROLES = {
    "admin": tuple(PERMISSIONS),
    "catalog_manager": ("catalog.write", "catalog.publish", "pricing.manage"),
}


def seed_rbac(session: Session) -> dict[str, Role]:
    """Idempotent: safe to run on every deployment."""

    permissions = {p.code: p for p in session.scalars(select(Permission))}
    for code, description in PERMISSIONS.items():
        if code not in permissions:
            permissions[code] = Permission(code=code, description=description)
            session.add(permissions[code])
    roles = {r.name: r for r in session.scalars(select(Role))}
    for name, codes in ROLES.items():
        role = roles.get(name)
        if role is None:
            role = roles[name] = Role(name=name)
            session.add(role)
        role.permissions = [permissions[code] for code in codes]
    return roles


def create_admin_user(session: Session, email: str, password: str) -> None:
    if len(password) < 12:
        raise click.ClickException("The password must contain at least 12 characters.")
    email = email.lower()
    if session.scalar(select(User.id).where(User.email == email)):
        raise click.ClickException("A user with this email already exists.")
    roles = seed_rbac(session)
    session.add(
        User(email=email, password_hash=generate_password_hash(password), roles=[roles["admin"]])
    )


JEWELRY_CATEGORIES = {
    "acier-inoxydable": ("Acier inoxydable", "colliers bracelets bagues boucles pendentifs"),
    "argent-925": ("Argent sterling 925", "colliers bagues bracelets boucles pendentifs"),
    "autres-bijoux": ("Autres bijoux", ""),
}
_PIECES = {
    "colliers": "Colliers",
    "bracelets": "Bracelets",
    "bagues": "Bagues",
    "boucles": "Boucles d'oreilles",
    "pendentifs": "Pendentifs",
}
JEWELRY_SUPPLIERS = ("branvas", "merryshine", "mynsu")


def seed_jewelry(session: Session) -> None:
    """Idempotent. Suppliers start disabled: none is connected until tested."""

    categories = {c.slug: c for c in session.scalars(select(Category))}

    def category(slug: str, name: str, parent: Category | None) -> Category:
        if slug not in categories:
            categories[slug] = Category(
                slug=slug, name=name, parent_id=parent.id if parent else None
            )
            session.add(categories[slug])
            session.flush()
        return categories[slug]

    root = category("bijoux", "Bijoux", None)
    for slug, (name, pieces) in JEWELRY_CATEGORIES.items():
        family = category(slug, name, root)
        for piece in pieces.split():
            category(f"{slug}-{piece}", _PIECES[piece], family)

    suppliers = {s.code: s for s in session.scalars(select(Supplier))}
    for code in JEWELRY_SUPPLIERS:
        if code not in suppliers:
            suppliers[code] = Supplier(
                name=code.capitalize() if code != "mynsu" else "MYNSU",
                code=code,
                adapter_key=code,
                is_active=False,
            )
            session.add(suppliers[code])
    session.flush()

    mynsu = suppliers["mynsu"].id
    if not session.scalar(
        select(SupplierReturnPolicy.id).where(SupplierReturnPolicy.supplier_id == mynsu)
    ):
        # Partner terms as published on 2026-12-11; check them before relying on them.
        session.add(
            SupplierReturnPolicy(
                supplier_id=mynsu,
                defect_claim_days=3,
                wrong_item_claim_days=3,
                lost_parcel_claim_days=30,
                change_of_mind_days=0,
                refund_conditions="Les commandes au prix partenaire sont des ventes fermes.",
                replacement_conditions="Défaut, erreur ou dommage au transport : remplacement "
                "ou avoir. Échange de taille : écrire dans les 15 jours suivant la livraison.",
                source_url="https://mynsujewelry.com/pages/partner-program-facts",
            )
        )


def register_commands(app: Flask) -> None:
    @app.cli.command("seed-jewelry")
    def seed_jewelry_command() -> None:
        with app.extensions["container"].database.session() as session:
            seed_jewelry(session)
        click.echo("Jewelry categories and suppliers are up to date.")

    @app.cli.command("seed-rbac")
    def seed_command() -> None:
        with app.extensions["container"].database.session() as session:
            seed_rbac(session)
        click.echo("Roles and permissions are up to date.")

    @app.cli.command("create-admin")
    @click.option("--email", prompt=True)
    @click.password_option()
    def create_admin_command(email: str, password: str) -> None:
        with app.extensions["container"].database.session() as session:
            create_admin_user(session, email, password)
        click.echo("Administrator created.")
