import re
from urllib.parse import urlsplit


class GitHubUrlError(ValueError):
    """Raised when a URL does not match the accepted GitHub repository format."""


_OWNER_PATTERN = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?\Z")
_REPOSITORY_PATTERN = re.compile(r"[A-Za-z0-9._-]{1,100}\Z")


def canonicalize_github_url(value: str) -> str:
    if not isinstance(value, str) or not value or value != value.strip():
        raise GitHubUrlError("Expected an HTTPS GitHub repository URL.")
    if any(ord(character) < 32 or ord(character) == 127 for character in value):
        raise GitHubUrlError("Control characters are not allowed.")

    try:
        parsed = urlsplit(value)
    except ValueError as exc:
        raise GitHubUrlError("Malformed repository URL.") from exc

    if parsed.scheme.lower() != "https":
        raise GitHubUrlError("Only HTTPS repository URLs are accepted.")
    if parsed.netloc.lower() != "github.com":
        raise GitHubUrlError("The URL host must be github.com without credentials or a port.")
    if parsed.query or parsed.fragment or "?" in value or "#" in value:
        raise GitHubUrlError("Query strings and fragments are not allowed.")
    if "%" in parsed.path:
        raise GitHubUrlError("Percent-encoded repository paths are not allowed.")

    segments = parsed.path.split("/")
    if len(segments) != 3 or segments[0] or not segments[1] or not segments[2]:
        raise GitHubUrlError("Expected exactly an owner and repository path.")

    owner, repository = segments[1:]
    if (
        not _OWNER_PATTERN.fullmatch(owner)
        or "--" in owner
        or not _REPOSITORY_PATTERN.fullmatch(repository)
        or repository in {".", ".."}
    ):
        raise GitHubUrlError("The owner or repository name is invalid.")

    return f"https://github.com/{owner.lower()}/{repository.lower()}"
