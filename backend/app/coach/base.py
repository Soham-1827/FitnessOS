from typing import Protocol


class CoachProvider(Protocol):
    """Sends one prompt to a hosted model and returns its raw text. Raises on any failure."""

    @property
    def name(self) -> str: ...

    @property
    def model(self) -> str: ...

    def complete(self, system: str, user: str) -> str: ...
