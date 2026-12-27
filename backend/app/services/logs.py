from datetime import date, datetime

from sqlalchemy.orm import Session

from app.schemas.logs import CheckinIn, CheckinOut, MealIn, MealOut, WaterIn, WaterOut


def add_water(db: Session, body: WaterIn, now: datetime) -> WaterOut:
    raise NotImplementedError


def delete_water(db: Session, log_id: int) -> None:
    raise NotImplementedError


def add_meal(db: Session, body: MealIn, now: datetime) -> MealOut:
    raise NotImplementedError


def delete_meal(db: Session, log_id: int) -> None:
    raise NotImplementedError


def save_checkin(db: Session, day: date, body: CheckinIn, now: datetime) -> CheckinOut:
    raise NotImplementedError
