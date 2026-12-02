import pytest
from pydantic import ValidationError

from app.ingestion.github_url import GitHubUrlError, canonicalize_github_url
from app.schemas.repository import RepositorySubmission


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (
            "https://github.com/ExampleOrg/RepoLens",
            "https://github.com/exampleorg/repolens",
        ),
        ("HTTPS://GITHUB.COM/octocat/Hello-World", "https://github.com/octocat/hello-world"),
    ],
)
def test_canonicalize_github_url(value: str, expected: str) -> None:
    assert canonicalize_github_url(value) == expected


@pytest.mark.parametrize(
    "value",
    [
        "http://github.com/owner/repo",
        "https://github.com.evil.example/owner/repo",
        "https://user@github.com/owner/repo",
        "https://github.com:443/owner/repo",
        "https://github.com/owner/repo?tab=readme",
        "https://github.com/owner/repo#readme",
        "https://github.com/owner/repo/",
        "https://github.com/owner/repo/extra",
        "https://github.com/owner%2frepo",
        " https://github.com/owner/repo",
        "https://github.com/../repo",
    ],
)
def test_reject_unsafe_or_noncanonical_github_urls(value: str) -> None:
    with pytest.raises(GitHubUrlError):
        canonicalize_github_url(value)


def test_repository_submission_normalizes_url_and_rejects_extra_fields() -> None:
    submission = RepositorySubmission(github_url="https://github.com/Example/Repo")

    assert submission.github_url == "https://github.com/example/repo"
    with pytest.raises(ValidationError):
        RepositorySubmission(github_url="https://github.com/example/repo", branch="main")


def test_repository_submission_rejects_unsafe_url() -> None:
    with pytest.raises(ValidationError):
        RepositorySubmission(github_url="https://github.com/owner/repo?redirect=example")
