import pytest

from app.config import AppConfig
from app.security import RateLimiter, is_loopback, limit_for


@pytest.mark.parametrize(
    ("host", "expected"),
    [
        ("127.0.0.1", True),
        ("127.8.9.1", True),
        ("::1", True),
        ("::ffff:127.0.0.1", True),  # an IPv4 client on a dual-stack socket
        ("192.168.1.5", False),
        ("10.0.0.1", False),
        ("::ffff:192.168.1.5", False),
        ("0.0.0.0", False),
        ("fe80::1", False),
        ("8.8.8.8", False),
        ("localhost", False),  # a name is not proof of anything
        ("127.0.0.1.evil.test", False),
        ("", False),
        (None, False),
    ],
)
def test_is_loopback(host: str | None, expected: bool) -> None:
    assert is_loopback(host) is expected


class TestRateLimiter:
    def test_refuses_above_the_limit(self) -> None:
        limiter = RateLimiter()
        assert [limiter.allow("a", 3, now=t) for t in (0, 1, 2, 3)] == [True, True, True, False]

    def test_window_slides(self) -> None:
        limiter = RateLimiter()
        assert limiter.allow("a", 2, now=0)
        assert limiter.allow("a", 2, now=30)
        assert not limiter.allow("a", 2, now=59.9)
        assert limiter.allow("a", 2, now=60)  # the first hit is a minute old
        assert not limiter.allow("a", 2, now=61)
        assert limiter.allow("a", 2, now=90)

    def test_refused_calls_do_not_extend_the_wait(self) -> None:
        limiter = RateLimiter()
        limiter.allow("a", 1, now=0)
        assert not any(limiter.allow("a", 1, now=t) for t in range(1, 60))
        assert limiter.allow("a", 1, now=60)

    def test_keys_are_independent(self) -> None:
        limiter = RateLimiter()
        assert limiter.allow("a", 1, now=0)
        assert limiter.allow("b", 1, now=0)


def test_expensive_paths_have_the_tightest_limits() -> None:
    refresh = limit_for("POST", "/api/briefing/refresh")
    ingest = limit_for("POST", "/api/ingest/xml")
    write = limit_for("POST", "/api/water")
    read = limit_for("GET", "/api/today")
    assert refresh[1] < ingest[1] < write[1] < read[1]
    assert len({refresh[0], ingest[0], write[0], read[0]}) == 4


class TestConfig:
    @pytest.mark.parametrize("blank", ["", "   "])
    def test_a_blank_token_or_key_is_unset(self, blank: str) -> None:
        # .env.example ships these blank; an empty token must never match an empty header
        config = AppConfig(ingest_token=blank, llm_provider=blank, anthropic_api_key=blank)
        assert config.ingest_token is None
        assert config.llm_provider is None
        assert config.anthropic_api_key is None

    def test_secrets_do_not_appear_when_printed(self) -> None:
        config = AppConfig(ingest_token="hush-token", openai_api_key="hush-key")
        assert "hush" not in repr(config)
        assert "hush" not in str(config.model_dump())

    def test_lists_are_split_and_trimmed(self) -> None:
        config = AppConfig(frontend_origins=" http://a:1 , http://b:2,", allowed_hosts="10.0.0.2")
        assert config.origins == ["http://a:1", "http://b:2"]
        assert config.hosts[-1] == "10.0.0.2"
        assert "localhost" in config.hosts
