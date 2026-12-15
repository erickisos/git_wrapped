from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date

from ..logic.stats import (
    get_busiest_day,
    get_busiest_month,
    get_busiest_weekday,
    get_daily_contributions,
    get_language_usage,
    get_longest_streak,
    get_monthly_contributions,
    get_total_contributions,
    get_weekday_contributions,
)
from .profile import (
    ContributionStreak,
    Month,
    ProfileStatistics,
    Weekday,
)


@dataclass(frozen=True, slots=True)
class WrappedProfile:
    statistics: tuple[ProfileStatistics, ...]
    contributions: int = field(init=False)
    daily_contributions: Mapping[date, int] = field(init=False)
    weekday_contributions: tuple[int, ...] = field(init=False)
    monthly_contributions: tuple[int, ...] = field(init=False)
    language_usage: Mapping[str, int] = field(init=False)
    longest_streak: ContributionStreak | None = field(init=False)
    busiest_weekday: Weekday | None = field(init=False)
    busiest_day: date | None = field(init=False)
    busiest_month: Month | None = field(init=False)

    def __post_init__(self) -> None:
        statistics = tuple(self.statistics)
        daily_contributions = get_daily_contributions(statistics)
        weekday_contributions = get_weekday_contributions(daily_contributions)
        monthly_contributions = get_monthly_contributions(daily_contributions)

        object.__setattr__(self, "statistics", statistics)
        object.__setattr__(
            self, "contributions", get_total_contributions(statistics)
        )
        object.__setattr__(self, "daily_contributions", daily_contributions)
        object.__setattr__(
            self, "weekday_contributions", weekday_contributions
        )
        object.__setattr__(
            self, "monthly_contributions", monthly_contributions
        )
        object.__setattr__(
            self, "language_usage", get_language_usage(statistics)
        )
        object.__setattr__(
            self, "longest_streak", get_longest_streak(daily_contributions)
        )
        object.__setattr__(
            self,
            "busiest_weekday",
            get_busiest_weekday(weekday_contributions),
        )
        object.__setattr__(
            self, "busiest_day", get_busiest_day(daily_contributions)
        )
        object.__setattr__(
            self,
            "busiest_month",
            get_busiest_month(monthly_contributions),
        )
