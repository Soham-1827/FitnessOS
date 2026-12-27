from typing import TypeVar

from sqlalchemy.orm import Session
from sqlalchemy.orm.interfaces import ORMOption

from app.errors import NotFoundError
from app.models import Base

T = TypeVar("T", bound=Base)


def get_or_404(db: Session, model: type[T], row_id: int, what: str, *options: ORMOption) -> T:
    row = db.get(model, row_id, options=options, populate_existing=bool(options))
    if row is None:
        raise NotFoundError(what)
    return row
