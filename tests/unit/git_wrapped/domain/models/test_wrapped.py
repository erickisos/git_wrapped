from datetime import date

from git_wrapped.domain.models.profile import (
    DailyContributions,
    Month,
    ProfileOrigin,
    ProfileStatistics,
    Weekday,
)
from git_wrapped.domain.models.wrapped import WrappedProfile


def profile(
    username: str,
    *contributions: tuple[date, int],
    language_usage: dict[str, int] | None = None,
) -> ProfileStatistics:
    return ProfileStatistics(
        avatar=None,
        username=username,
        base_url="https://github.com",
        origin=ProfileOrigin.GITHUB,
        daily_contributions=tuple(
            DailyContributions(day, count) for day, count in contributions
        ),
        language_usage=language_usage or {},
    )


def test_wrapped_profile_defaults_to_empty_aggregates():
    wrapped = WrappedProfile(())

    assert wrapped.contributions == 0
    assert wrapped.daily_contributions == {}
    assert wrapped.language_usage == {}
    assert wrapped.longest_streak is None
    assert wrapped.busiest_weekday is None
    assert wrapped.busiest_day is None
    assert wrapped.busiest_month is None


def test_wrapped_profile_aggregates_profiles_from_daily_contributions():
    wrapped = WrappedProfile(
        (
            profile(
                "octocat",
                (date(2025, 1, 6), 3),
                (date(2025, 1, 7), 2),
                language_usage={"Python": 2},
            ),
            profile(
                "monalisa",
                (date(2025, 1, 6), 4),
                (date(2025, 2, 3), 5),
                language_usage={"Python": 1, "TypeScript": 3},
            ),
        )
    )

    assert wrapped.daily_contributions == {
        date(2025, 1, 6): 7,
        date(2025, 1, 7): 2,
        date(2025, 2, 3): 5,
    }
    assert wrapped.contributions == sum(wrapped.daily_contributions.values())
    assert wrapped.contributions == 14
    assert wrapped.language_usage == {"Python": 3, "TypeScript": 3}
    assert wrapped.busiest_weekday is Weekday.MONDAY
    assert wrapped.busiest_day == date(2025, 1, 6)
    assert wrapped.busiest_month is Month.JANUARY
    assert wrapped.longest_streak is not None
    assert wrapped.longest_streak.start_date == date(2025, 1, 6)
    assert wrapped.longest_streak.end_date == date(2025, 1, 7)
