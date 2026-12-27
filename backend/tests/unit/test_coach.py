"""What a model may say, what it is sent, and how each provider's answer is read.

The SDK clients are replaced by fakes, so no key is used and nothing leaves the machine.
"""

import json
from types import SimpleNamespace
from typing import Any

import anthropic
import openai
import pytest
from google import genai
from google.genai.interactions import Interaction
from pydantic import SecretStr

import app.coach as coach
from app.coach.generate import write_takeaways
from app.coach.grounding import is_grounded, keep_grounded, known_numbers
from app.coach.reply import REPLY_SCHEMA, CoachError, parse_reply
from app.coach.summary import EventFact, PlannedFact
from app.config import AppConfig
from app.enums import MetricName, OverloadStatus, Tone
from app.schemas.insights import Takeaway
from tests.support.briefing import fact, lift, summary
from tests.support.llm import GOOD, SECRET, FakeLLM, reply

FACTS = summary(
    fact(MetricName.SLEEP_HOURS, 6.43, 8, delta=-0.71),
    fact(MetricName.STEPS, 8248.29, 9000, delta=-1312),
    fact(MetricName.HRV, 57.8, delta=-6.2, tone=Tone.CAUTION),
    training_load_ratio=1.32,
    lifts=[lift("bench press", OverloadStatus.PROGRESSED, 2.7)],
    planned=PlannedFact(name="Pull", focus="pull", intensity="moderate"),
    events=[
        EventFact(
            title="10K race",
            kind="race",
            intensity="high",
            starts_at_local="Thursday 2026-03-19 18:30",
            hours_until=33,
        )
    ],
)


class TestGrounding:
    @pytest.mark.parametrize(
        "text",
        [
            "No numbers at all.",
            "You averaged 6.43 h.",
            "You averaged 6.4 h.",
            "You averaged about 6 h.",
            "Sleep is down 0.7 h.",  # -0.71: the sentence carries the sign
            "Steps averaged 8,248.",
            "Steps averaged 8248.",
            "Steps averaged about 8,200.",
            "Steps averaged 8.2k.",
            "HRV averaged 58 ms.",
            "Load is 1.3 times your usual.",
            "Aim for 82.5 kg for 10 reps.",
            "Your target is 9,000 steps and 8 hours.",
            "The 10K race is on Thursday at 18:30.",
            "The race starts at 6:30 pm.",
            "It is 33 hours away.",
        ],
    )
    def test_facts_in_any_usual_spelling(self, text: str) -> None:
        assert is_grounded(text, known_numbers(FACTS))

    @pytest.mark.parametrize(
        "text",
        [
            "You averaged 5.9 h.",
            "You averaged 6.9 h.",
            "Sleep fell by 1.4 h.",
            "Steps averaged 9,600.",  # near neither the average nor the target
            "Steps averaged 8.9k.",
            "Burn 640 kcal today.",
            "Your HRV fell 23%.",
            "Load 97.5 kg today.",
            "The race starts at 21:45.",
            "You slept 6.43 h and burned 4321 kcal.",  # one true number does not excuse the other
        ],
    )
    def test_numbers_that_are_not_facts(self, text: str) -> None:
        assert not is_grounded(text, known_numbers(FACTS))

    def test_the_title_is_checked_too(self) -> None:
        true = Takeaway(title="Sleep is short", body="You averaged 6.4 h.")
        invented = Takeaway(title="Burn 640 kcal", body="Off you go.")
        assert keep_grounded([invented, true], FACTS) == [true]


class TestReply:
    def test_reads_every_field(self) -> None:
        (item,) = parse_reply(reply("Rest.", metric="hrv", tone="alert"))
        assert (item.title, item.body) == ("Point A", "Rest.")
        assert (item.metric, item.tone) == (MetricName.HRV, Tone.ALERT)

    @pytest.mark.parametrize("raw", [f"```json\n{GOOD}\n```", f"Here you go:\n{GOOD}\nEnjoy."])
    def test_text_around_the_json(self, raw: str) -> None:
        assert len(parse_reply(raw)) == 2

    @pytest.mark.parametrize(
        "raw",
        [
            "",
            "sorry",
            "{",
            "null",
            "[]",
            "{}",
            '{"takeaways": null}',
            '{"takeaways": [{"title": "Secret diagnosis"}]}',
            reply("x", tone="furious"),
            reply("x", metric="mood"),
            reply("x" * 5000),
            reply("   "),
        ],
    )
    def test_anything_else_is_an_error_that_does_not_quote_it(self, raw: str) -> None:
        with pytest.raises(CoachError) as caught:
            parse_reply(raw)
        assert "Secret" not in str(caught.value)

    def test_the_schema_lists_what_the_parser_accepts(self) -> None:
        item = REPLY_SCHEMA["properties"]["takeaways"]["items"]["properties"]
        assert item["tone"]["enum"] == [tone.value for tone in Tone]
        assert set(item) <= set(Takeaway.model_fields)


class TestWriting:
    def test_sends_the_summary_and_nothing_else(self) -> None:
        fake = FakeLLM()
        assert len(write_takeaways(fake, FACTS)) == 2
        ((system, user),) = fake.prompts
        sent = json.loads(user)
        assert sent == json.loads(FACTS.model_dump_json())
        assert "10K race" not in system

    def test_never_more_than_three(self) -> None:
        fake = FakeLLM(reply("One.", "Two.", "Three.", "Four."))
        assert len(write_takeaways(fake, FACTS)) == 3

    @pytest.mark.parametrize(
        "answer", [reply("Only one."), reply("Burn 4321 kcal.", "Rest."), RuntimeError(SECRET)]
    )
    def test_too_little_left_is_an_error_without_details(self, answer: str | Exception) -> None:
        with pytest.raises(CoachError) as caught:
            write_takeaways(FakeLLM(answer), FACTS)
        assert SECRET not in str(caught.value)


class TestChoosingAProvider:
    @pytest.mark.parametrize("name", ["anthropic", "openai", "gemini"])
    def test_by_name(self, name: str) -> None:
        key = {f"{name}_api_key": SecretStr(SECRET)}
        found = coach.get_provider(AppConfig(llm_provider=name, llm_model="my-model", **key))
        assert found is not None
        assert (found.name, found.model) == (name, "my-model")
        default = coach.get_provider(AppConfig(llm_provider=name, **key))
        assert default is not None
        assert default.model

    @pytest.mark.parametrize("name", ["anthropic", "openai", "gemini"])
    def test_without_its_key_there_is_none(self, name: str) -> None:
        other = {"openai_api_key" if name == "anthropic" else "anthropic_api_key": SECRET}
        assert coach.get_provider(AppConfig(llm_provider=name, **other)) is None

    def test_a_key_alone_does_not_switch_it_on(self) -> None:
        assert coach.get_provider(AppConfig(anthropic_api_key=SecretStr(SECRET))) is None


class FakeSDK:
    """Stands in for any of the three clients: records the request and gives a fixed answer."""

    def __init__(self, answer: Any) -> None:
        self.answer = answer
        self.options: dict[str, Any] = {}
        self.request: dict[str, Any] = {}
        self.messages = self.responses = self.interactions = SimpleNamespace(create=self.create)

    def __call__(self, **options: Any) -> "FakeSDK":
        self.options = options
        return self

    def __enter__(self) -> "FakeSDK":
        return self

    def __exit__(self, *_: object) -> None:
        return None

    def create(self, **request: Any) -> Any:
        self.request = request
        return self.answer


def claude(text: str, stop: str = "end_turn") -> SimpleNamespace:
    thinking = SimpleNamespace(type="thinking", thinking="hmm")
    return SimpleNamespace(
        stop_reason=stop, content=[thinking, SimpleNamespace(type="text", text=text)]
    )


def finished(text: str, status: str = "completed") -> SimpleNamespace:
    return SimpleNamespace(status=status, output_text=text)


def gemini(text: str, status: str = "completed") -> Interaction:
    return Interaction.model_construct(status=status, output_text=text)


SDKS = {
    "anthropic": (anthropic, "Anthropic", claude, "max_tokens"),
    "openai": (openai, "OpenAI", finished, "incomplete"),
    "gemini": (genai, "Client", gemini, "incomplete"),
}


@pytest.mark.parametrize("name", sorted(SDKS))
class TestProviders:
    def provider(self, name: str) -> Any:
        key = {f"{name}_api_key": SecretStr(SECRET)}
        return coach.get_provider(AppConfig(llm_provider=name, llm_model="my-model", **key))

    def test_request_and_answer(self, name: str, monkeypatch: pytest.MonkeyPatch) -> None:
        module, client, answer, _ = SDKS[name]
        sdk = FakeSDK(answer(GOOD))
        monkeypatch.setattr(module, client, sdk)
        assert self.provider(name).complete("be brief", '{"date": 1}') == GOOD
        assert sdk.options["api_key"] == SECRET
        assert sdk.request["model"] == "my-model"
        sent = json.dumps(sdk.request)
        assert "be brief" in sent
        assert json.dumps('{"date": 1}') in sent
        assert SECRET not in sent
        # The page is waiting, so a hung connection has to end
        assert 0 < (sdk.options.get("timeout") or sdk.request["timeout"]) <= 60

    def test_health_data_is_not_kept(self, name: str, monkeypatch: pytest.MonkeyPatch) -> None:
        module, client, answer, _ = SDKS[name]
        sdk = FakeSDK(answer(GOOD))
        monkeypatch.setattr(module, client, sdk)
        self.provider(name).complete("s", "u")
        if name != "anthropic":  # which has no such option
            assert sdk.request["store"] is False

    def test_an_answer_cut_short_is_an_error(
        self, name: str, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        module, client, answer, stopped = SDKS[name]
        monkeypatch.setattr(module, client, FakeSDK(answer(GOOD, stopped)))
        with pytest.raises(CoachError):
            self.provider(name).complete("s", "u")
