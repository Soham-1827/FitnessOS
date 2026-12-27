from datetime import date

from app.analytics.series import Series


def energy_balance(intake: Series, active: Series, resting_kcal: float) -> dict[date, float]:
    """intake - (resting + active), only for days present in both series. Negative is a deficit."""
    return {day: intake[day] - (resting_kcal + active[day]) for day in intake if day in active}
