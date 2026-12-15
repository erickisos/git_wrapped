import logging
import subprocess
from collections.abc import Callable
from dataclasses import replace
from urllib.parse import urlparse

from ...domain.models.profile import ProfileOrigin, ProfileStatistics
from ...domain.ports.output import ForFetchingGitStats
from .github_graphql_mapper import (
    GithubGraphqlMappingError,
    GithubGraphqlResponse,
    get_commit_repository_ids,
    map_commit_language_usage,
    map_github_graphql_profile,
)

RunGh = Callable[[tuple[str, ...]], str]
logger = logging.getLogger(__name__)

_QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    login
    avatarUrl
    contributionsCollection(from: $from, to: $to) {
      contributionCalendar {
        weeks {
          contributionDays {
            date
            contributionCount
          }
        }
      }
      commitContributionsByRepository(maxRepositories: 100) {
        repository {
          primaryLanguage {
            name
          }
        }
        contributions(first: 100) {
          nodes {
            commitCount
          }
          pageInfo {
            hasNextPage
            endCursor
          }
        }
      }
    }
  }
}
""".strip()

_LANGUAGE_QUERY = """
query($ids: [ID!]!) {
  nodes(ids: $ids) {
    ... on Repository {
      id
      primaryLanguage {
        name
      }
    }
  }
}
""".strip()


def run_gh(command: tuple[str, ...]) -> str:
    result = subprocess.run(
        command,
        check=True,
        capture_output=True,
        text=True,
        timeout=30,
    )
    return result.stdout


class GithubCliProvider(ForFetchingGitStats):
    def __init__(
        self,
        username: str,
        hostname: str,
        run_gh: RunGh = run_gh,
    ) -> None:
        parsed_url = urlparse(f"https://{hostname}")
        if not parsed_url.hostname or parsed_url.netloc != hostname:
            raise ValueError(f"Invalid GitHub hostname: {hostname}")

        self.__username = username
        self.__hostname = hostname
        self.__base_url = f"https://{hostname}"
        self.__run_gh = run_gh

    def get_stats(self, year: int) -> ProfileStatistics | None:
        command = (
            "gh",
            "api",
            "graphql",
            "--hostname",
            self.__hostname,
            "-f",
            f"query={_QUERY}",
            "-F",
            f"login={self.__username}",
            "-F",
            f"from={year}-01-01T00:00:00Z",
            "-F",
            f"to={year}-12-31T23:59:59Z",
        )

        try:
            raw_json = self.__run_gh(command)
            profile = map_github_graphql_profile(
                GithubGraphqlResponse(
                    base_url=self.__base_url,
                    origin=(
                        ProfileOrigin.GITHUB
                        if self.__hostname == "github.com"
                        else ProfileOrigin.GITHUB_ENTERPRISE
                    ),
                    raw_json=raw_json,
                )
            )
        except (
            OSError,
            subprocess.SubprocessError,
            GithubGraphqlMappingError,
        ) as error:
            logger.warning(
                "Skipping %s profile %r: %s",
                self.__hostname,
                self.__username,
                error,
            )
            return None

        try:
            commit_search_json = self.__run_gh(
                (
                    "gh",
                    "api",
                    "--hostname",
                    self.__hostname,
                    "--paginate",
                    "--slurp",
                    "-X",
                    "GET",
                    "search/commits",
                    "-f",
                    f"q=author:{self.__username} "
                    f"author-date:{year}-01-01..{year}-12-31",
                    "-f",
                    "per_page=100",
                )
            )
            repository_ids = get_commit_repository_ids(commit_search_json)
            if not repository_ids:
                return profile

            repository_languages_json = []
            for offset in range(0, len(repository_ids), 100):
                language_command = [
                    "gh",
                    "api",
                    "graphql",
                    "--hostname",
                    self.__hostname,
                    "-f",
                    f"query={_LANGUAGE_QUERY}",
                ]
                for repository_id in repository_ids[offset : offset + 100]:
                    language_command.extend(("-F", f"ids[]={repository_id}"))
                repository_languages_json.append(
                    self.__run_gh(tuple(language_command))
                )
            return replace(
                profile,
                language_usage=map_commit_language_usage(
                    commit_search_json,
                    tuple(repository_languages_json),
                ),
            )
        except (
            OSError,
            subprocess.SubprocessError,
            GithubGraphqlMappingError,
        ) as error:
            logger.warning(
                "Language usage unavailable for %s profile %r: %s",
                self.__hostname,
                self.__username,
                error,
            )
            return profile
