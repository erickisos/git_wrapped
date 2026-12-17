import json
from datetime import date
from typing import Any

import pytest

from git_wrapped.adapters.output.github_graphql_mapper import (
    GithubGraphqlMappingError,
    map_commit_counts_by_repository,
    map_commit_language_usage,
    map_github_graphql_profile,
)
from git_wrapped.domain.models.profile import ProfileOrigin

_BASE_URL = "https://github.example.com"
_ORIGIN = ProfileOrigin.GITHUB_ENTERPRISE


def profile_payload(
    *,
    weeks: list[dict[str, Any]] | None = None,
    repositories: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    return {
        "data": {
            "user": {
                "login": "octocat",
                "avatarUrl": "https://github.example.com/avatar.png",
                "contributionsCollection": {
                    "contributionCalendar": {"weeks": weeks or []},
                    "commitContributionsByRepository": repositories or [],
                },
            }
        }
    }


def map_profile(payload: Any):
    return map_github_graphql_profile(
        json.dumps(payload),
        base_url=_BASE_URL,
        origin=_ORIGIN,
    )


def repository_language(
    repository_id: str,
    language: str | None,
) -> dict[str, Any]:
    return {
        "id": repository_id,
        "primaryLanguage": None if language is None else {"name": language},
    }


def test_map_github_graphql_profile_maps_identity_and_origin():
    result = map_profile(profile_payload())

    assert result.avatar == "https://github.example.com/avatar.png"
    assert result.username == "octocat"
    assert result.base_url == _BASE_URL
    assert result.origin is _ORIGIN


def test_map_github_graphql_profile_sorts_contribution_days():
    payload = profile_payload(
        weeks=[
            {
                "contributionDays": [
                    {"date": "2025-01-02", "contributionCount": 3},
                    {"date": "2025-01-01", "contributionCount": 1},
                ]
            }
        ]
    )

    result = map_profile(payload)

    assert tuple(
        (contribution.date, contribution.count)
        for contribution in result.daily_contributions
    ) == ((date(2025, 1, 1), 1), (date(2025, 1, 2), 3))


def test_map_github_graphql_profile_aggregates_repository_languages():
    payload = profile_payload(
        repositories=[
            {
                "repository": {"primaryLanguage": {"name": "Python"}},
                "contributions": {
                    "nodes": [{"commitCount": 2}, {"commitCount": 4}]
                },
            },
            {
                "repository": {"primaryLanguage": {"name": "TypeScript"}},
                "contributions": {"nodes": [{"commitCount": 3}]},
            },
            {
                "repository": {"primaryLanguage": {"name": "Python"}},
                "contributions": {"nodes": [{"commitCount": 1}]},
            },
        ]
    )

    assert map_profile(payload).language_usage == {
        "Python": 7,
        "TypeScript": 3,
    }


def test_map_github_graphql_profile_skips_missing_primary_language():
    payload = profile_payload(
        repositories=[
            {
                "repository": {"primaryLanguage": None},
                "contributions": {"nodes": [{"commitCount": 3}]},
            }
        ]
    )

    assert map_profile(payload).language_usage == {}


@pytest.mark.parametrize(
    "payload",
    (
        {"errors": [{"message": "Not authorized"}]},
        {"data": {"user": None}},
        {"data": {"user": {"login": "octocat"}}},
    ),
)
def test_map_github_graphql_profile_rejects_invalid_response_structure(
    payload,
):
    with pytest.raises(GithubGraphqlMappingError):
        map_profile(payload)


@pytest.mark.parametrize(
    ("day", "message"),
    (
        ({"contributionCount": 1}, "Invalid contribution day"),
        (
            {"date": "not-a-date", "contributionCount": 1},
            "Invalid contribution day",
        ),
        (
            {"date": "2025-01-01", "contributionCount": None},
            "Invalid contribution day",
        ),
    ),
)
def test_map_github_graphql_profile_rejects_invalid_contribution_day(
    day,
    message,
):
    payload = profile_payload(weeks=[{"contributionDays": [day]}])

    with pytest.raises(GithubGraphqlMappingError, match=message):
        map_profile(payload)


@pytest.mark.parametrize(
    "raw_json",
    ("", "{", "not json"),
)
def test_map_github_graphql_profile_rejects_invalid_json(raw_json):
    with pytest.raises(
        GithubGraphqlMappingError, match="Invalid GraphQL JSON"
    ):
        map_github_graphql_profile(
            raw_json,
            base_url=_BASE_URL,
            origin=_ORIGIN,
        )


@pytest.mark.parametrize(
    ("payload", "expected"),
    (
        ({"items": [{"repository": {"node_id": "repo-1"}}]}, {"repo-1": 1}),
        (
            [
                {"items": [{"repository": {"node_id": "repo-1"}}]},
                {"items": [{"repository": {"node_id": "repo-2"}}]},
            ],
            {"repo-1": 1, "repo-2": 1},
        ),
        (
            [
                {
                    "items": [
                        {"repository": {"node_id": "repo-2"}},
                        {"repository": {"node_id": "repo-1"}},
                        {"repository": {"node_id": "repo-2"}},
                    ]
                }
            ],
            {"repo-2": 2, "repo-1": 1},
        ),
        ([{"items": []}, {"items": []}], {}),
    ),
)
def test_map_commit_counts_by_repository(payload, expected):
    result = map_commit_counts_by_repository(json.dumps(payload))

    assert result == expected
    assert list(result) == list(expected)


def test_map_commit_counts_by_repository_ignores_invalid_node_id():
    payload = {
        "items": [
            {"repository": {}},
            {"repository": {"node_id": None}},
            {"repository": {"node_id": 42}},
        ]
    }

    assert map_commit_counts_by_repository(json.dumps(payload)) == {}


@pytest.mark.parametrize(
    "payload",
    (
        {},
        {"items": None},
        {"items": {}},
        {"items": [None]},
        {"items": [{}]},
        {"items": [{"repository": None}]},
    ),
)
def test_map_commit_counts_by_repository_rejects_invalid_structure(payload):
    with pytest.raises(GithubGraphqlMappingError):
        map_commit_counts_by_repository(json.dumps(payload))


@pytest.mark.parametrize("raw_json", ("", "{", "not json"))
def test_map_commit_counts_by_repository_rejects_invalid_json(raw_json):
    with pytest.raises(
        GithubGraphqlMappingError,
        match="Invalid commit search JSON",
    ):
        map_commit_counts_by_repository(raw_json)


def test_map_commit_language_usage_aggregates_batches_and_orders_languages():
    commit_counts = {"repo-python": 2, "repo-typescript": 1, "repo-java": 1}
    first_batch = json.dumps(
        {
            "data": {
                "nodes": [
                    repository_language("repo-python", "Python"),
                    repository_language("repo-typescript", "TypeScript"),
                ]
            }
        }
    )
    second_batch = json.dumps(
        {
            "data": {
                "nodes": [
                    repository_language("repo-java", "Java"),
                ]
            }
        }
    )

    result = map_commit_language_usage(
        commit_counts,
        (first_batch, second_batch),
    )

    assert list(result.items()) == [
        ("Python", 2),
        ("Java", 1),
        ("TypeScript", 1),
    ]


def test_map_commit_language_usage_combines_repositories_by_language():
    languages = json.dumps(
        {
            "data": {
                "nodes": [
                    repository_language("repo-1", "Python"),
                    repository_language("repo-2", "Python"),
                ]
            }
        }
    )

    assert map_commit_language_usage(
        {"repo-1": 2, "repo-2": 3},
        (languages,),
    ) == {"Python": 5}


def test_map_commit_language_usage_skips_null_and_language_less_nodes():
    languages = json.dumps(
        {
            "data": {
                "nodes": [
                    None,
                    repository_language("repo-1", None),
                    {"id": None, "primaryLanguage": {"name": "Python"}},
                ]
            }
        }
    )

    assert map_commit_language_usage({"repo-1": 2}, (languages,)) == {}


def test_map_commit_language_usage_preserves_unknown_repository_behavior():
    languages = json.dumps(
        {"data": {"nodes": [repository_language("unknown", "Python")]}}
    )

    assert map_commit_language_usage({}, (languages,)) == {"Python": 0}


@pytest.mark.parametrize(
    "payload",
    (
        {},
        {"data": None},
        {"data": {}},
        {"data": {"nodes": {}}},
        {"data": {"nodes": ["not a repository"]}},
        {"data": {"nodes": [{"id": "repo-1", "primaryLanguage": "Python"}]}},
    ),
)
def test_map_commit_language_usage_rejects_invalid_structure(payload):
    with pytest.raises(GithubGraphqlMappingError):
        map_commit_language_usage({}, (json.dumps(payload),))


@pytest.mark.parametrize("raw_json", ("", "{", "not json"))
def test_map_commit_language_usage_rejects_invalid_json(raw_json):
    with pytest.raises(
        GithubGraphqlMappingError, match="Invalid language JSON"
    ):
        map_commit_language_usage({}, (raw_json,))
