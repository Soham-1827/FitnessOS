from dataclasses import dataclass

from app.enums import Band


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
    raise NotImplementedError


def band_for(score: int) -> Band:
    raise NotImplementedError
