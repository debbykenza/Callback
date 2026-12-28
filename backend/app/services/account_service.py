"""Suppression d'un compte et de tout ce qui s'y rattache."""

from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from app.database import Base
from app.models import User


def _owned_rows(table, user_id: str):
    """Condition SQL : les lignes de `table` rattachees a ce compte, directement ou non.
    None si la table n'a aucun lien avec les comptes."""
    if table is User.__table__:
        return table.c.id == user_id
    conditions = []
    for fk in table.foreign_keys:
        parent = fk.column.table
        if parent is table:
            continue
        owned = _owned_rows(parent, user_id)
        if owned is not None:
            conditions.append(fk.parent.in_(select(fk.column).where(owned)))
    return or_(*conditions) if conditions else None


def delete_account(db: Session, user_id: str) -> None:
    """Suit les cles etrangeres jusqu'a `users` : une table ajoutee plus tard est couverte sans
    rien changer ici, a condition d'avoir une cle etrangere vers une table deja rattachee."""
    for table in reversed(Base.metadata.sorted_tables):  # les tables dependantes d'abord
        owned = _owned_rows(table, user_id)
        if owned is not None:
            db.execute(delete(table).where(owned))
    db.commit()
