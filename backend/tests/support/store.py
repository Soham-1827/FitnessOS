"""Direct database access for arranging state and checking what was really written."""

from datetime import date
from typing import Any, TypeVar

from sqlalchemy import Engine, delete, func, select
from sqlalchemy.orm import Session

from app.models import Base, DailyMetrics

T = TypeVar("T", bound=Base)


class Store:
    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    def session(self) -> Session:
        return Session(self.engine, expire_on_commit=False)

    def add(self, *rows: Base) -> None:
        with self.session() as session, session.begin():
            session.add_all(rows)

    def all(self, model: type[T], *where: Any, order_by: Any = None) -> list[T]:
        query = select(model).where(*where)
        if order_by is not None:
            query = query.order_by(order_by)
        with self.session() as session:
            return list(session.scalars(query).unique())

    def count(self, model: type[Base], *where: Any) -> int:
        with self.session() as session:
            return session.scalar(select(func.count()).select_from(model).where(*where)) or 0

    def day(self, day: str) -> DailyMetrics | None:
        with self.session() as session:
            return session.get(DailyMetrics, date.fromisoformat(day))

    def wipe(self) -> None:
        with self.session() as session, session.begin():
            for table in reversed(Base.metadata.sorted_tables):
                session.execute(delete(table))
