import logging
from datetime import date
from pathlib import Path

import click

from .adapters.output.cli_renderer import CliRenderer
from .adapters.output.github_cli_provider import GithubCliProvider
from .adapters.output.png_renderer import PngRenderer
from .domain.ports.output import ForFetchingGitStats, ForRenderingWrappedStats
from .domain.services.wrapped_service import WrappedService


class ClickHandler(logging.Handler):
    COLORS = {
        logging.DEBUG: "cyan",
        logging.INFO: "green",
        logging.WARNING: "yellow",
        logging.ERROR: "red",
        logging.CRITICAL: "bright_red",
    }

    def emit(self, record: logging.LogRecord) -> None:
        try:
            click.secho(
                self.format(record),
                fg=self.COLORS.get(record.levelno),
                err=record.levelno >= logging.WARNING,
            )
        except Exception:
            self.handleError(record)


def initialize_logger(verbosity_level: int = 0) -> logging.Logger:
    logger = logging.getLogger("git_wrapped")
    logger.setLevel(
        logging.WARNING
        if verbosity_level == 0
        else logging.INFO
        if verbosity_level == 1
        else logging.DEBUG
    )
    logger.propagate = False

    if not any(
        isinstance(handler, ClickHandler) for handler in logger.handlers
    ):
        handler = ClickHandler()
        handler.setFormatter(logging.Formatter("%(levelname)s: %(message)s"))
        logger.addHandler(handler)

    return logger


def initialize_providers(
    profiles: tuple[str, ...],
) -> tuple[ForFetchingGitStats, ...]:
    providers = []
    for profile in profiles:
        username, separator, host = profile.rpartition("@")
        if not separator:
            username = profile
            host = "github.com"
        if not username or not host:
            raise click.BadParameter(
                f"Invalid GitHub profile: {profile!r}",
                param_hint="--github",
            )
        providers.append(
            GithubCliProvider(username, host),
        )
    return tuple(providers)


def initialize_renderers(
    year: int,
    output_dir: Path,
) -> tuple[ForRenderingWrappedStats, ...]:
    return (CliRenderer(year), PngRenderer(year, output_dir))


@click.command
@click.option(
    "-gh",
    "--github",
    "github_profiles",
    multiple=True,
    required=True,
    help="USERNAME or USERNAME@HOST. May be supplied more than once.",
)
@click.option("-y", "--year", type=int)
@click.option(
    "--output-dir",
    type=click.Path(path_type=Path, file_okay=False),
    default=Path("git-wrapped-output"),
    show_default=True,
)
@click.option("-v", "--verbose", count=True)
def main(
    github_profiles: tuple[str, ...],
    year: int | None,
    output_dir: Path,
    verbose: int,
) -> None:
    selected_year = year if year is not None else date.today().year
    logger = initialize_logger(verbose)
    logger.info("Generating %s Wrapped for %s", selected_year, github_profiles)

    service = WrappedService(
        initialize_providers(github_profiles),
        initialize_renderers(selected_year, output_dir),
    )
    profile, output_paths = service.its_a_wrap(selected_year)

    logger.info("Generated Wrapped from %s profiles", len(profile.statistics))
    for output_path in output_paths:
        click.echo(f"Created {output_path}")


if __name__ == "__main__":
    main()
