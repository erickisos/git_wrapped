from pathlib import Path

from ..models.wrapped import WrappedProfile
from ..ports.input import ForCalculatingWrappedData
from ..ports.output import ForFetchingGitStats, ForRenderingWrappedStats


class WrappedService(ForCalculatingWrappedData):
    def __init__(
        self,
        providers: tuple[ForFetchingGitStats, ...],
        renderers: tuple[ForRenderingWrappedStats, ...],
    ) -> None:
        self.__providers = providers
        self.__renderers = renderers

    def its_a_wrap(self, year: int) -> tuple[WrappedProfile, tuple[Path, ...]]:
        statistics = (
            provider.get_stats(year) for provider in self.__providers
        )
        wrapped_profile = WrappedProfile(
            statistics=tuple(
                stats for stats in statistics if stats is not None
            )
        )
        rendered_files = (
            renderer.render(wrapped_profile) for renderer in self.__renderers
        )
        return wrapped_profile, tuple(
            file for file in rendered_files if file is not None
        )
