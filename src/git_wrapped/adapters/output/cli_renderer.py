import click

from ...domain.models.wrapped import WrappedProfile
from ...domain.ports.output import ForRenderingWrappedStats


class CliRenderer(ForRenderingWrappedStats):
    def __init__(self, year: int) -> None:
        self.__year = year

    def render(self, profile: WrappedProfile) -> None:
        click.secho(f"Git Wrapped {self.__year}", fg="green", bold=True)
        self._row("Profiles", str(len(profile.statistics)))
        for statistics in profile.statistics:
            self._row(
                "Profile",
                f"{statistics.username} ({statistics.origin.value})",
            )
        self._row("Contributions", str(profile.contributions))
        self._row("Most used languages", self._format_languages(profile))
        self._row("Longest streak", self._format_streak(profile))
        self._row(
            "Most productive weekday",
            profile.busiest_weekday.name.title()
            if profile.busiest_weekday is not None
            else "N/A",
        )
        self._row(
            "Most productive day",
            profile.busiest_day.isoformat()
            if profile.busiest_day is not None
            else "N/A",
        )
        self._row(
            "Most productive month",
            profile.busiest_month.name.title()
            if profile.busiest_month is not None
            else "N/A",
        )

    @staticmethod
    def _format_languages(profile: WrappedProfile) -> str:
        if not profile.language_usage:
            return "N/A"
        return ", ".join(
            f"{language} ({count})"
            for language, count in profile.language_usage.items()
        )

    @staticmethod
    def _format_streak(profile: WrappedProfile) -> str:
        if profile.longest_streak is None:
            return "N/A"
        days = (
            profile.longest_streak.end_date - profile.longest_streak.start_date
        ).days + 1
        return f"{days} days"

    @staticmethod
    def _row(label: str, value: str) -> None:
        click.secho(f"{label}: ", fg="cyan", nl=False)
        click.secho(value, fg="bright_white")
