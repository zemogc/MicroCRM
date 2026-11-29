from sqlmodel import Session, SQLModel, select, func, col

# Largest OFFSET SQLite and MySQL accept (signed 64-bit); a larger skip was a 500
MAX_SKIP = 2**63 - 1


def apply_ordering(statement, model: type[SQLModel], order_by: str, order_dir: str, default: str):
    """Order by a real column of the model; unknown fields fall back to the default.

    Ties are broken by id: without a unique last key the engine may return tied rows in a
    different order on each page (MySQL DATETIME keeps whole seconds), repeating or skipping rows.
    """
    field = order_by if order_by in model.model_fields else default
    ascending = order_dir.lower() == "asc"
    columns = [col(getattr(model, field)), col(model.id)]
    return statement.order_by(*(c.asc() if ascending else c.desc() for c in columns))


def count_rows(session: Session, statement) -> int:
    """Total rows matched by a select statement (before pagination)"""
    return session.exec(select(func.count()).select_from(statement.subquery())).one()
