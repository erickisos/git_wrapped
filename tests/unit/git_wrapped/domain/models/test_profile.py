from datetime import date

import pytest

from git_wrapped.domain.models.profile import ContributionStreak


@pytest.mark.parametrize(
    ("_description", "start_date", "end_date", "expected"),
    (
        (
            "One-day contribution has inclusive duration",
            date(2025, 1, 1),
            date(2025, 1, 1),
            1,
        ),
        (
            "Multiple-day streak has inclusive duration",
            date(2025, 1, 1),
            date(2025, 1, 7),
            7,
        ),
    ),
)
def test_contribution_streak_days_are_inclusive(
    _description: str,
    start_date: date,
    end_date: date,
    expected: int,
):
    actual = ContributionStreak(start_date, end_date)

    assert actual.days == expected
