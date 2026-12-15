from pathlib import Path

from git_wrapped.domain.models.profile import ProfileOrigin, ProfileStatistics
from git_wrapped.domain.models.wrapped import WrappedProfile
from git_wrapped.domain.services.wrapped_service import WrappedService


class FakeProvider:
    def __init__(self, statistics: ProfileStatistics | None) -> None:
        self.statistics = statistics
        self.years = []

    def get_stats(self, year: int) -> ProfileStatistics | None:
        self.years.append(year)
        return self.statistics


class SpyRenderer:
    def __init__(self, output_path: Path | None = None) -> None:
        self.output_path = output_path
        self.profiles = []

    def render(self, profile: WrappedProfile) -> Path | None:
        self.profiles.append(profile)
        return self.output_path


def test_service_fetches_available_profiles_and_calls_renderers():
    statistics = ProfileStatistics(
        avatar=None,
        username="octocat",
        base_url="https://github.com",
        origin=ProfileOrigin.GITHUB,
    )
    available_provider = FakeProvider(statistics)
    unavailable_provider = FakeProvider(None)
    file_renderer = SpyRenderer(Path("wrapped.png"))
    console_renderer = SpyRenderer()

    profile, output_paths = WrappedService(
        (available_provider, unavailable_provider),
        (file_renderer, console_renderer),
    ).its_a_wrap(2025)

    assert available_provider.years == [2025]
    assert unavailable_provider.years == [2025]
    assert profile.statistics == (statistics,)
    assert file_renderer.profiles == [profile]
    assert console_renderer.profiles == [profile]
    assert output_paths == (Path("wrapped.png"),)
