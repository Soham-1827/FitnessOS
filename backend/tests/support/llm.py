"""A stand-in for a hosted model. Nothing here, or in the app under test, touches a network."""

import json
from collections.abc import Callable, Sequence
from typing import Any

import pytest

import app.coach as coach

SECRET = "sk-not-a-real-key"


def reply(*bodies: str, **fields: Any) -> str:
    """What a well-behaved model answers: one takeaway per body."""
    items = [{"title": f"Point {'ABCDE'[n]}", "body": b} for n, b in enumerate(bodies)]
    return json.dumps({"takeaways": [{**item, **fields} for item in items]})


GOOD = reply("Sleep comes first tonight.", "Keep the bar speed honest.")


class FakeLLM:
    name = "anthropic"
    model = "test-model"

    def __init__(self, answer: str | Exception | Callable[[str], str] = GOOD) -> None:
        self.answer = answer
        self.prompts: list[tuple[str, str]] = []

    def complete(self, system: str, user: str) -> str:
        self.prompts.append((system, user))
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer(user) if callable(self.answer) else self.answer


def install(monkeypatch: pytest.MonkeyPatch, fake: FakeLLM | None) -> None:
    monkeypatch.setattr(coach, "get_provider", lambda config: fake)


def bodies(briefing: dict[str, Any]) -> Sequence[str]:
    return [t["body"] for t in briefing["takeaways"]]
