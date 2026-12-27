from datetime import date, datetime

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.enums import Source
from app.errors import AppError
from app.models import DailyCheckin, MealLog, WaterLog
from app.schemas.logs import CheckinIn, CheckinOut, MealIn, MealOut, WaterIn, WaterOut
from app.services.lookup import get_or_404
from app.services.settings import get_settings
from app.time import local_date


def add_water(
    db: Session, body: WaterIn, now: datetime, source: Source = Source.MANUAL
) -> WaterOut:
    row = WaterLog(amount_ml=body.amount_ml, logged_at=body.logged_at or now, source=source)
    db.add(row)
    db.flush()
    db.refresh(row)
    return WaterOut.model_validate(row)


def delete_water(db: Session, log_id: int) -> None:
    db.delete(get_or_404(db, WaterLog, log_id, "Water entry"))


def add_meal(db: Session, body: MealIn, now: datetime, source: Source = Source.MANUAL) -> MealOut:
    row = MealLog(
        **body.model_dump(exclude={"logged_at"}), logged_at=body.logged_at or now, source=source
    )
    db.add(row)
    db.flush()
    db.refresh(row)
    return MealOut.model_validate(row)


def delete_meal(db: Session, log_id: int) -> None:
    db.delete(get_or_404(db, MealLog, log_id, "Meal"))


def save_checkin(db: Session, day: date, body: CheckinIn, now: datetime) -> CheckinOut:
    if day > local_date(now, get_settings(db).timezone):
        raise AppError("future_day", "You can only check in for today or a past day.", 422)
    values = {**body.model_dump(), "source": Source.MANUAL, "updated_at": now}
    row = db.execute(
        insert(DailyCheckin)
        .values(date=day, **values)
        .on_conflict_do_update(index_elements=[DailyCheckin.date], set_=values)
        .returning(DailyCheckin)
        .execution_options(populate_existing=True)
    ).scalar_one()
    return CheckinOut.model_validate(row)
