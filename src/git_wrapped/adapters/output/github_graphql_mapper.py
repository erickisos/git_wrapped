import json
from builtins import frozendict  # type: ignore[attr-defined]
from collections import defaultdict
from collections.abc import Mapping
from datetime import date
from typing import Any

from ...domain.models.profile import (
    DailyContributions,
    ProfileOrigin,
    ProfileStatistics,
)


class GithubGraphqlMappingError(ValueError):
    """The GraphQL response cannot be mapped to profile statistics."""


def _mapping(value: Any, name: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise GithubGraphqlMappingError(f"Missing or invalid {name}")
    return value


def _sequence(value: Any, name: str) -> list[Any]:
    if not isinstance(value, list):
        raise GithubGraphqlMappingError(f"Missing or invalid {name}")
    return value


def map_commit_counts_by_repository(raw_json: str) -> Mapping[str, int]:
    try:
        payload = json.loads(raw_json)
    except json.JSONDecodeError as error:
        raise GithubGraphqlMappingError(
            "Invalid commit search JSON"
        ) from error

    commits_by_repository: defaultdict[str, int] = defaultdict(int)
    pages = payload if isinstance(payload, list) else [payload]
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
    return frozendict(commits_by_repository)


def map_commit_language_usage(
    commit_counts: Mapping[str, int],
    repository_languages_json: tuple[str, ...],
) -> Mapping[str, int]:
    try:
        language_payloads = tuple(
            _mapping(json.loads(raw_json), "repository languages")
            for raw_json in repository_languages_json
        )
    except json.JSONDecodeError as error:
        raise GithubGraphqlMappingError("Invalid language JSON") from error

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
                languages[language] += commit_counts.get(repository_id, 0)

    ordered = sorted(languages.items(), key=lambda item: (-item[1], item[0]))
    return frozendict(ordered)


def map_github_graphql_profile(
    raw_json: str,
    *,
    base_url: str,
    origin: ProfileOrigin,
) -> ProfileStatistics:
    try:
        payload = _mapping(json.loads(raw_json), "response")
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
        base_url=base_url,
        origin=origin,
        daily_contributions=tuple(
            sorted(contributions, key=lambda contribution: contribution.date)
        ),
        language_usage=languages,
    )
