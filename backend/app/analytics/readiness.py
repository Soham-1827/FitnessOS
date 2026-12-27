from dataclasses import dataclass

from app.enums import Band

READY_FROM, MODERATE_FROM = 70, 45
NO_BASELINE = "Baseline needs 7 days of data"


@dataclass(frozen=True, slots=True)
class ReadinessInput:
    sleep_hours: float | None
    sleep_target_hours: float
    hrv: float | None
    hrv_baseline: float | None
    resting_heart_rate: float | None
    rhr_baseline: float | None
    load_ratio: float | None
    energy: int | None = None
    soreness: int | None = None


@dataclass(frozen=True, slots=True)
class ComponentScore:
    key: str  # sleep, hrv, rhr, load, checkin
    label: str
    score: int | None
    weight: float
    detail: str


@dataclass(frozen=True, slots=True)
class ReadinessResult:
    score: int | None
    band: Band | None
    components: tuple[ComponentScore, ...]


def score_readiness(data: ReadinessInput) -> ReadinessResult:
    """Weighted mean of available components, weights renormalised. See the design doc table.

    Always returns all five components. score and band are None unless sleep or HRV is scored.
    """
    sleep, hrv = _sleep(data), _hrv(data)
    scored = (sleep, hrv, _rhr(data), _load(data), _checkin(data))
    components = tuple(
        ComponentScore(part.key, part.label, _rounded(part.score), part.weight, part.detail)
        for part in scored
    )
    if sleep.score is None and hrv.score is None:
        return ReadinessResult(None, None, components)

    available = [(part.score, part.weight) for part in scored if part.score is not None]
    total = sum(weight for _, weight in available)
    score = round(sum(value * weight for value, weight in available) / total)
    return ReadinessResult(score, band_for(score), components)


def band_for(score: int) -> Band:
    if score >= READY_FROM:
        return Band.READY
    return Band.MODERATE if score >= MODERATE_FROM else Band.RECOVER


@dataclass(frozen=True, slots=True)
class _Part:
    key: str
    label: str
    score: float | None
    weight: float
    detail: str


def _linear(value: float, worst: float, best: float) -> float:
    """0 at `worst`, 100 at `best`, clamped. `best` may be the smaller number."""
    return min(1.0, max(0.0, (value - worst) / (best - worst))) * 100


def _rounded(score: float | None) -> int | None:
    return None if score is None else round(score)


def _sleep(data: ReadinessInput) -> _Part:
    hours, target = data.sleep_hours, data.sleep_target_hours
    if hours is None or target <= 0:
        return _Part("sleep", "Sleep", None, 0.35, "No sleep recorded for last night")
    score = _linear(hours / target, worst=0.60, best=1.0)
    return _Part("sleep", "Sleep", score, 0.35, f"{hours:.1f} h, target {target:g} h")


def _hrv(data: ReadinessInput) -> _Part:
    if data.hrv is None:
        return _Part("hrv", "HRV", None, 0.30, "No HRV recorded today")
    if not data.hrv_baseline:
        return _Part("hrv", "HRV", None, 0.30, NO_BASELINE)
    score = _linear(data.hrv / data.hrv_baseline, worst=0.75, best=1.05)
    detail = f"{data.hrv:.0f} ms, 30-day baseline {data.hrv_baseline:.0f} ms"
    return _Part("hrv", "HRV", score, 0.30, detail)


def _rhr(data: ReadinessInput) -> _Part:
    label = "Resting heart rate"
    if data.resting_heart_rate is None:
        return _Part("rhr", label, None, 0.15, "No resting heart rate recorded today")
    if not data.rhr_baseline:
        return _Part("rhr", label, None, 0.15, NO_BASELINE)
    score = _linear(data.resting_heart_rate / data.rhr_baseline, worst=1.12, best=0.98)
    detail = f"{data.resting_heart_rate:.0f} bpm, 30-day baseline {data.rhr_baseline:.0f} bpm"
    return _Part("rhr", label, score, 0.15, detail)


def _load(data: ReadinessInput) -> _Part:
    if data.load_ratio is None:
        return _Part("load", "Training load", None, 0.10, "Needs three weeks of logged sessions")
    score = _linear(data.load_ratio, worst=1.8, best=1.0)
    detail = f"Last 7 days at {data.load_ratio:.2f}x your 4-week average"
    return _Part("load", "Training load", score, 0.10, detail)


def _checkin(data: ReadinessInput) -> _Part:
    answers = [
        _linear(value, worst, best)
        for value, worst, best in ((data.energy, 1, 5), (data.soreness, 5, 1))
        if value is not None
    ]
    if not answers:
        return _Part("checkin", "Check-in", None, 0.10, "Not answered yet")
    said = [
        f"{name} {value} of 5"
        for name, value in (("energy", data.energy), ("soreness", data.soreness))
        if value is not None
    ]
    detail = ", ".join(said).capitalize()
    return _Part("checkin", "Check-in", sum(answers) / len(answers), 0.10, detail)
