"""Response envelope and shared base models."""

import datetime as dt
from typing import Annotated, Generic, Literal, TypeVar

import pydantic
from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints

T = TypeVar("T")

MAX_ID = 2**31 - 1  # ids are Postgres integers
FIRST_YEAR, LAST_YEAR = 2000, 2100


def _storable(value: str) -> str:
    """Postgres text holds neither NUL nor lone surrogates, though JSON can carry both."""
    if "\x00" in value or any("\ud800" <= char <= "\udfff" for char in value):
        raise ValueError("Contains characters that cannot be stored.")
    return value


def _plausible(value: dt.date) -> dt.date:
    """Dates near year 1 or 9999 overflow when converted between timezones."""
    if not FIRST_YEAR <= value.year < LAST_YEAR:
        raise ValueError(f"Use a date between {FIRST_YEAR} and {LAST_YEAR}.")
    return value


def _utc(value: dt.datetime) -> dt.datetime:
    """One spelling per moment: what a write returns matches what later reads return."""
    return value.astimezone(dt.UTC)


Storable = AfterValidator(_storable)
ShortText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120), Storable
]
Notes = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000), Storable]
AwareDatetime = Annotated[pydantic.AwareDatetime, AfterValidator(_plausible), AfterValidator(_utc)]
Day = Annotated[dt.date, AfterValidator(_plausible)]
RowId = Annotated[int, Field(ge=1, le=MAX_ID)]


class Schema(BaseModel):
    """Output model. Readable from ORM objects."""

    model_config = ConfigDict(from_attributes=True)


class Payload(BaseModel):
    """Input model. Unknown fields are an error so typos do not vanish silently."""

    model_config = ConfigDict(extra="forbid")


class Meta(BaseModel):
    total: int
    limit: int
    offset: int


class ApiError(BaseModel):
    code: str
    message: str
    hints: list[str] = []


class Envelope(BaseModel, Generic[T]):
    success: Literal[True] = True
    data: T
    error: None = None
    meta: Meta | None = None


class ErrorEnvelope(BaseModel):
    success: Literal[False] = False
    data: None = None
    error: ApiError
    meta: None = None


class Deleted(BaseModel):
    deleted: int


__all__ = [
    "MAX_ID",
    "ApiError",
    "AwareDatetime",
    "Day",
    "Deleted",
    "Envelope",
    "ErrorEnvelope",
    "Meta",
    "Notes",
    "Payload",
    "RowId",
    "Schema",
    "ShortText",
    "Storable",
]
