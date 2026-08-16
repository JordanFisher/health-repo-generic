"""Helper for generating GitHub links for chat output."""

import subprocess

# Repository configuration -- SET THIS to your own "<owner>/<repo>" before using
# the github_link() helper, or links will point nowhere.
GITHUB_REPO = "YOUR-GITHUB-USER/health-repo"

# Set to True to generate github:// links that open in iOS/Android app
USE_APP_LINKS = True


def get_current_branch() -> str:
    """Get the current git branch name."""
    result = subprocess.run(
        ["git", "branch", "--show-current"],
        capture_output=True,
        text=True,
        check=True,
    )
    return result.stdout.strip()


def github_link(path: str, branch: str | None = None, app: bool | None = None) -> str:
    """
    Generate a GitHub link for chat output.

    Use this when sharing file links in conversation so the user can click to open.
    Do NOT use this for links inside files - those should remain relative.

    Args:
        path: Relative path from repo root (e.g., "discussions/2512-foo.md")
        branch: Git branch (defaults to current branch)
        app: If True, use github:// scheme for iOS/Android app. Defaults to USE_APP_LINKS.

    Returns:
        Full GitHub URL like:
        https://github.com/YOUR-GITHUB-USER/health-repo/blob/branch/path
        or (if app=True):
        github://github.com/YOUR-GITHUB-USER/health-repo/blob/branch/path

    Example:
        >>> github_link("deep-research/2601-example-topic.md")
        'github://github.com/YOUR-GITHUB-USER/health-repo/blob/main/deep-research/2601-example-topic.md'
    """
    if branch is None:
        branch = get_current_branch()

    if app is None:
        app = USE_APP_LINKS

    # Normalize path - remove leading ./ or /
    path = path.lstrip("./").lstrip("/")

    scheme = "github" if app else "https"
    return f"{scheme}://github.com/{GITHUB_REPO}/blob/{branch}/{path}"


def github_link_with_line(
    path: str, line: int, branch: str | None = None, app: bool | None = None
) -> str:
    """
    Generate a GitHub link with line number anchor.

    Args:
        path: Relative path from repo root
        line: Line number to link to
        branch: Git branch (defaults to current branch)
        app: If True, use github:// scheme for iOS/Android app

    Returns:
        GitHub URL with line anchor like:
        https://github.com/YOUR-GITHUB-USER/health-repo/blob/branch/path#L42
    """
    base = github_link(path, branch, app)
    return f"{base}#L{line}"


# Convenience function for common paths
def link_discussion(name: str) -> str:
    """Generate link to a discussion document."""
    return github_link(f"discussions/{name}")


def link_proposal(proposal_dir: str) -> str:
    """Generate link to a proposal document."""
    return github_link(f"proposals/{proposal_dir}/proposal.md")


def link_deep_research(research_dir: str) -> str:
    """Generate link to a deep research report."""
    return github_link(f"deep-research/{research_dir}/report.md")
