from pathlib import Path
from typing import Protocol

from ..models.wrapped import WrappedProfile
from .output import ForFetchingGitStats, ForRenderingWrappedStats


class ForCalculatingWrappedData(Protocol):
    def __init__(
        self,
        providers: tuple[ForFetchingGitStats, ...],
        renderers: tuple[ForRenderingWrappedStats, ...],
    ) -> None: ...

    def its_a_wrap(
        self, year: int
    ) -> tuple[WrappedProfile, tuple[Path, ...]]: ...
