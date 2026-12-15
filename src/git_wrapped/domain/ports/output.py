from pathlib import Path
from typing import Protocol

from ..models.profile import ProfileStatistics
from ..models.wrapped import WrappedProfile


class ForFetchingGitStats(Protocol):
    def get_stats(self, year: int) -> ProfileStatistics | None: ...


class ForRenderingWrappedStats(Protocol):
    def render(self, profile: WrappedProfile) -> Path | None: ...
