from builtins import frozendict  # type: ignore[attr-defined]
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from enum import IntEnum, StrEnum

_EMPTY_LANGUAGE_USAGE: Mapping[str, int] = frozendict({})


class ProfileOrigin(StrEnum):
    GITHUB = "github"
    GITHUB_ENTERPRISE = "github-enterprise"


class Weekday(IntEnum):
    MONDAY = 0
    TUESDAY = 1
    WEDNESDAY = 2
    THURSDAY = 3
    FRIDAY = 4
    SATURDAY = 5
    SUNDAY = 6


class Month(IntEnum):
    JANUARY = 1
    FEBRUARY = 2
    MARCH = 3
    APRIL = 4
    MAY = 5
    JUNE = 6
    JULY = 7
    AUGUST = 8
    SEPTEMBER = 9
    OCTOBER = 10
    NOVEMBER = 11
    DECEMBER = 12


@dataclass(frozen=True, slots=True)
class DailyContributions:
    date: date
    count: int


@dataclass(frozen=True, slots=True)
class ContributionStreak:
    start_date: date
    end_date: date


@dataclass(frozen=True, slots=True)
class ProfileStatistics:
    avatar: str | None
    username: str
    base_url: str
    origin: ProfileOrigin
    daily_contributions: tuple[DailyContributions, ...] = ()
    language_usage: Mapping[str, int] = _EMPTY_LANGUAGE_USAGE

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "daily_contributions", tuple(self.daily_contributions)
        )
        object.__setattr__(
            self, "language_usage", frozendict(self.language_usage)
        )

    @property
    def total_contributions(self) -> int:
        return sum(day.count for day in self.daily_contributions)
