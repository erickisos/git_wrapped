import json
from datetime import date

from git_wrapped.adapters.output.github_graphql_mapper import (
    GithubGraphqlMappingError,
    GithubGraphqlResponse,
    get_commit_repository_ids,
    map_commit_language_usage,
    map_github_graphql_profile,
)
from git_wrapped.domain.models.profile import ProfileOrigin


def response(payload: dict) -> GithubGraphqlResponse:
    return GithubGraphqlResponse(
        base_url="https://github.example.com",
        origin=ProfileOrigin.GITHUB_ENTERPRISE,
        raw_json=json.dumps(payload),
    )


def test_map_github_graphql_profile_maps_calendar_and_languages():
    payload = {
        "data": {
            "user": {
                "login": "octocat",
                "avatarUrl": "https://github.example.com/avatar.png",
                "contributionsCollection": {
                    "contributionCalendar": {
                        "weeks": [
                            {
                                "contributionDays": [
                                    {
                                        "date": "2025-01-02",
                                        "contributionCount": 3,
                                    },
                                    {
                                        "date": "2025-01-01",
                                        "contributionCount": 1,
                                    },
                                ]
                            }
                        ]
                    },
                    "commitContributionsByRepository": [
                        {
                            "repository": {
                                "primaryLanguage": {"name": "Python"}
                            },
                            "contributions": {
                                "nodes": [
                                    {"commitCount": 2},
                                    {"commitCount": 4},
                                ]
                            },
                        },
                        {
                            "repository": {
                                "primaryLanguage": {"name": "TypeScript"}
                            },
                            "contributions": {"nodes": [{"commitCount": 3}]},
                        },
                        {
                            "repository": {
                                "primaryLanguage": {"name": "Python"}
                            },
                            "contributions": {"nodes": [{"commitCount": 1}]},
                        },
                    ],
                },
            }
        }
    }

    result = map_github_graphql_profile(response(payload))

    assert result.avatar == "https://github.example.com/avatar.png"
    assert result.username == "octocat"
    assert result.origin is ProfileOrigin.GITHUB_ENTERPRISE
    assert tuple(
        (contribution.date, contribution.count)
        for contribution in result.daily_contributions
    ) == ((date(2025, 1, 1), 1), (date(2025, 1, 2), 3))
    assert result.language_usage == {"Python": 7, "TypeScript": 3}


def test_map_commit_language_usage_counts_search_results():
    search = json.dumps(
        [
            {
                "items": [
                    {"repository": {"node_id": "python"}},
                    {"repository": {"node_id": "python"}},
                    {"repository": {"node_id": "typescript"}},
                ]
            }
        ]
    )
    languages = json.dumps(
        {
            "data": {
                "nodes": [
                    {
                        "id": "python",
                        "primaryLanguage": {"name": "Python"},
                    },
                    {
                        "id": "typescript",
                        "primaryLanguage": {"name": "TypeScript"},
                    },
                ]
            }
        }
    )

    assert get_commit_repository_ids(search) == ("python", "typescript")
    assert map_commit_language_usage(search, (languages,)) == {
        "Python": 2,
        "TypeScript": 1,
    }


def test_map_github_graphql_profile_rejects_invalid_responses():
    invalid_payloads = (
        {"errors": [{"message": "Not authorized"}]},
        {"data": {"user": None}},
        {"data": {"user": {"login": "octocat"}}},
    )

    for payload in invalid_payloads:
        try:
            map_github_graphql_profile(response(payload))
        except GithubGraphqlMappingError:
            continue
        raise AssertionError(f"Expected mapping to fail for {payload!r}")
