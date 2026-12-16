from builtins import frozendict  # type: ignore[attr-defined]
from collections import defaultdict
from collections.abc import Mapping
from datetime import date, timedelta
from ..models.profile import (
    ContributionStreak,
    Month,
    ProfileStatistics,
    Weekday,
)


def get_daily_contributions(
    statistics: tuple[ProfileStatistics, ...],
) -> Mapping[date, int]:
    totals: defaultdict[date, int] = defaultdict(int)
    for profile in statistics:
        for contribution in profile.daily_contributions:
            totals[contribution.date] += contribution.count
    return frozendict(totals)


def get_language_usage(
    statistics: tuple[ProfileStatistics, ...],
) -> Mapping[str, int]:
    totals: defaultdict[str, int] = defaultdict(int)
    for profile in statistics:
        for language, count in profile.language_usage.items():
            totals[language] += count
    ordered = sorted(totals.items(), key=lambda item: (-item[1], item[0]))
    return frozendict(ordered)


def get_total_contributions(
    statistics: tuple[ProfileStatistics, ...],
) -> int:
    return sum(profile.total_contributions for profile in statistics)


def get_longest_streak(
    daily_contributions: Mapping[date, int],
) -> ContributionStreak | None:
    active_days = sorted(
        day for day, count in daily_contributions.items() if count > 0
    )
    longest: ContributionStreak | None = None
    current_start: date | None = None
    previous: date | None = None

    for day in active_days:
        if previous != day - timedelta(days=1):
            current_start = day
        if current_start is not None and (
            longest is None
            or day - current_start > longest.end_date - longest.start_date
        ):
            longest = ContributionStreak(current_start, day)
        previous = day

    return longest


def get_weekday_contributions(
    daily_contributions: Mapping[date, int],
) -> tuple[int, ...]:
    totals = [0] * len(Weekday)
    for day, count in daily_contributions.items():
        totals[day.weekday()] += count
    return tuple(totals)


def get_busiest_weekday(
    weekday_contributions: tuple[int, ...],
) -> Weekday | None:
    if not weekday_contributions or max(weekday_contributions) == 0:
        return None
    return Weekday(weekday_contributions.index(max(weekday_contributions)))


def get_busiest_day(
    daily_contributions: Mapping[date, int],
) -> date | None:
    totals = {
        day: count for day, count in daily_contributions.items() if count > 0
    }
    if not totals:
        return None
    return min(totals, key=lambda day: (-totals[day], day))


def get_monthly_contributions(
    daily_contributions: Mapping[date, int],
) -> tuple[int, ...]:
    totals = [0] * len(Month)
    for day, count in daily_contributions.items():
        totals[day.month - 1] += count
    return tuple(totals)


def get_busiest_month(
    monthly_contributions: tuple[int, ...],
) -> Month | None:
    if not monthly_contributions or max(monthly_contributions) == 0:
        return None
    return Month(monthly_contributions.index(max(monthly_contributions)) + 1)
