import json
from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from types import MappingProxyType
from typing import Any

from ...domain.models.profile import (
    DailyContributions,
    ProfileOrigin,
    ProfileStatistics,
)


class GithubGraphqlMappingError(ValueError):
    """The GraphQL response cannot be mapped to profile statistics."""


@dataclass(frozen=True, slots=True)
class GithubGraphqlResponse:
    base_url: str
    origin: ProfileOrigin
    raw_json: str


def _mapping(value: Any, name: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise GithubGraphqlMappingError(f"Missing or invalid {name}")
    return value


def _sequence(value: Any, name: str) -> list[Any]:
    if not isinstance(value, list):
        raise GithubGraphqlMappingError(f"Missing or invalid {name}")
    return value


def get_commit_repository_ids(raw_json: str) -> tuple[str, ...]:
    try:
        payload = json.loads(raw_json)
    except json.JSONDecodeError as error:
        raise GithubGraphqlMappingError(
            "Invalid commit search JSON"
        ) from error

    pages = payload if isinstance(payload, list) else [payload]
    repository_ids = []
    for page in pages:
        page_data = _mapping(page, "commit search page")
        for item in _sequence(page_data.get("items"), "commit search items"):
            repository = _mapping(
                _mapping(item, "commit search item").get("repository"),
                "commit repository",
            )
            repository_id = repository.get("node_id")
            if (
                isinstance(repository_id, str)
                and repository_id not in repository_ids
            ):
                repository_ids.append(repository_id)
    return tuple(repository_ids)


def map_commit_language_usage(
    commit_search_json: str,
    repository_languages_json: tuple[str, ...],
) -> Mapping[str, int]:
    try:
        search_payload = json.loads(commit_search_json)
        language_payloads = tuple(
            _mapping(json.loads(raw_json), "repository languages")
            for raw_json in repository_languages_json
        )
    except json.JSONDecodeError as error:
        raise GithubGraphqlMappingError("Invalid language JSON") from error

    commits_by_repository: defaultdict[str, int] = defaultdict(int)
    pages = (
        search_payload
        if isinstance(search_payload, list)
        else [search_payload]
    )
    for page in pages:
        page_data = _mapping(page, "commit search page")
        for item in _sequence(page_data.get("items"), "commit search items"):
            repository = _mapping(
                _mapping(item, "commit search item").get("repository"),
                "commit repository",
            )
            repository_id = repository.get("node_id")
            if isinstance(repository_id, str):
                commits_by_repository[repository_id] += 1

    languages: defaultdict[str, int] = defaultdict(int)
    for language_payload in language_payloads:
        data = _mapping(language_payload.get("data"), "language data")
        for node in _sequence(data.get("nodes"), "repository language nodes"):
            if node is None:
                continue
            repository = _mapping(node, "repository language node")
            repository_id = repository.get("id")
            primary_language = repository.get("primaryLanguage")
            if not isinstance(repository_id, str) or primary_language is None:
                continue
            language = _mapping(primary_language, "primary language").get(
                "name"
            )
            if isinstance(language, str):
                languages[language] += commits_by_repository[repository_id]

    ordered = sorted(languages.items(), key=lambda item: (-item[1], item[0]))
    return MappingProxyType(dict(ordered))


def map_github_graphql_profile(
    response: GithubGraphqlResponse,
) -> ProfileStatistics:
    try:
        payload = _mapping(json.loads(response.raw_json), "response")
    except json.JSONDecodeError as error:
        raise GithubGraphqlMappingError("Invalid GraphQL JSON") from error

    errors = payload.get("errors")
    if errors:
        raise GithubGraphqlMappingError(f"GraphQL returned errors: {errors}")

    data = _mapping(payload.get("data"), "data")
    user = _mapping(data.get("user"), "user")
    collection = _mapping(
        user.get("contributionsCollection"), "contributions collection"
    )
    calendar = _mapping(
        collection.get("contributionCalendar"), "contribution calendar"
    )

    contributions = []
    for week in _sequence(calendar.get("weeks"), "calendar weeks"):
        week_data = _mapping(week, "calendar week")
        for day in _sequence(
            week_data.get("contributionDays"), "contribution days"
        ):
            day_data = _mapping(day, "contribution day")
            try:
                contribution_date = date.fromisoformat(day_data["date"])
                count = int(day_data["contributionCount"])
            except (KeyError, TypeError, ValueError) as error:
                raise GithubGraphqlMappingError(
                    "Invalid contribution day"
                ) from error
            contributions.append(DailyContributions(contribution_date, count))

    languages: defaultdict[str, int] = defaultdict(int)
    repositories = collection.get("commitContributionsByRepository", [])
    for contribution in _sequence(repositories, "repository contributions"):
        repository_contribution = _mapping(
            contribution, "repository contribution"
        )
        repository = _mapping(
            repository_contribution.get("repository"), "repository"
        )
        primary_language = repository.get("primaryLanguage")
        if primary_language is None:
            continue
        language = _mapping(primary_language, "primary language").get("name")
        if not isinstance(language, str):
            raise GithubGraphqlMappingError("Invalid primary language")

        repository_commits = _mapping(
            repository_contribution.get("contributions"),
            "commit contributions",
        )
        for node in _sequence(
            repository_commits.get("nodes"), "commit contribution nodes"
        ):
            node_data = _mapping(node, "commit contribution")
            try:
                languages[language] += int(node_data["commitCount"])
            except (KeyError, TypeError, ValueError) as error:
                raise GithubGraphqlMappingError(
                    "Invalid commit contribution"
                ) from error

    username = user.get("login")
    avatar = user.get("avatarUrl")
    if not isinstance(username, str) or not (
        avatar is None or isinstance(avatar, str)
    ):
        raise GithubGraphqlMappingError("Invalid profile identity")

    return ProfileStatistics(
        avatar=avatar,
        username=username,
        base_url=response.base_url,
        origin=response.origin,
        daily_contributions=tuple(
            sorted(contributions, key=lambda contribution: contribution.date)
        ),
        language_usage=dict(languages),
    )
