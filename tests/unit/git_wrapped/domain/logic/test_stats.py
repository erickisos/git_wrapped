from datetime import date

import pytest

from git_wrapped.domain.logic.stats import (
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
from git_wrapped.domain.models.profile import (
    ContributionStreak,
    DailyContributions,
    Month,
    ProfileOrigin,
    ProfileStatistics,
    Weekday,
)


def profile(
    *contributions: tuple[date, int],
    language_usage: dict[str, int] | None = None,
) -> ProfileStatistics:
    return ProfileStatistics(
        avatar=None,
        username="octocat",
        base_url="https://github.com",
        origin=ProfileOrigin.GITHUB,
        daily_contributions=tuple(
            DailyContributions(day, count) for day, count in contributions
        ),
        language_usage=language_usage or {},
    )


@pytest.mark.parametrize(
    ("statistics", "expected"),
    (
        ((), {}),
        (
            (
                profile((date(2025, 1, 1), 3)),
                profile(
                    (date(2025, 1, 1), 2),
                    (date(2025, 1, 2), 4),
                ),
            ),
            {date(2025, 1, 1): 5, date(2025, 1, 2): 4},
        ),
    ),
)
def test_get_daily_contributions(statistics, expected):
    assert get_daily_contributions(statistics) == expected


def test_get_daily_contributions_does_not_create_missing_days_on_access():
    daily_contributions = get_daily_contributions(())
    missing_day = date(2025, 1, 1)

    with pytest.raises(KeyError):
        daily_contributions[missing_day]

    assert missing_day not in daily_contributions


def test_get_language_usage_aggregates_and_orders_profiles():
    statistics = (
        profile(language_usage={"Python": 2, "Java": 1}),
        profile(language_usage={"Python": 3, "TypeScript": 4}),
    )

    assert list(get_language_usage(statistics).items()) == [
        ("Python", 5),
        ("TypeScript", 4),
        ("Java", 1),
    ]


@pytest.mark.parametrize(
    ("statistics", "expected"),
    (
        ((), 0),
        ((profile((date(2025, 1, 1), 3)),), 3),
        (
            (
                profile((date(2025, 1, 1), 3)),
                profile((date(2025, 1, 1), 2), (date(2025, 1, 2), 4)),
            ),
            9,
        ),
    ),
)
def test_get_total_contributions(statistics, expected):
    assert get_total_contributions(statistics) == expected


@pytest.mark.parametrize(
    ("daily_contributions", "expected"),
    (
        ({}, None),
        ({date(2025, 1, 1): 0}, None),
        (
            {
                date(2025, 1, 1): 1,
                date(2025, 1, 2): 2,
                date(2025, 1, 3): 1,
                date(2025, 1, 4): 1,
            },
            ContributionStreak(date(2025, 1, 1), date(2025, 1, 4)),
        ),
    ),
)
def test_get_longest_streak(daily_contributions, expected):
    assert get_longest_streak(daily_contributions) == expected


@pytest.mark.parametrize(
    ("aggregate", "expected"),
    (
        (get_weekday_contributions, (22, 5, 0, 0, 0, 0, 0)),
        (
            get_monthly_contributions,
            (13, 14, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0),
        ),
    ),
)
def test_get_period_contributions(aggregate, expected):
    daily_contributions = {
        date(2025, 1, 6): 8,
        date(2025, 1, 7): 5,
        date(2025, 2, 3): 7,
        date(2025, 2, 10): 7,
    }

    assert aggregate(daily_contributions) == expected


@pytest.mark.parametrize(
    ("get_busiest", "contributions", "expected"),
    (
        (get_busiest_weekday, (22, 5, 0, 0, 0, 0, 0), Weekday.MONDAY),
        (get_busiest_weekday, (0, 0, 0, 0, 0, 0, 0), None),
        (
            get_busiest_day,
            {date(2025, 1, 6): 8, date(2025, 1, 7): 5},
            date(2025, 1, 6),
        ),
        (get_busiest_day, {date(2025, 1, 1): 0}, None),
        (
            get_busiest_month,
            (13, 14, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0),
            Month.FEBRUARY,
        ),
        (get_busiest_month, (0,) * len(Month), None),
    ),
)
def test_get_busiest_period(get_busiest, contributions, expected):
    assert get_busiest(contributions) == expected
