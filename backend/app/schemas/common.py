"""Response envelope and shared base models."""

from typing import Annotated, Generic, Literal, TypeVar

from pydantic import AwareDatetime, BaseModel, ConfigDict, StringConstraints

T = TypeVar("T")

ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Notes = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]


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
    "ApiError",
    "AwareDatetime",
    "Deleted",
    "Envelope",
    "ErrorEnvelope",
    "Meta",
    "Notes",
    "Payload",
    "Schema",
    "ShortText",
]
