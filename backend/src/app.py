from __future__ import annotations

import os
import json
from pathlib import Path

from .config import get_settings
from .gemini_client import GeminiReviewer
from .github_client import GitHubClient, PullRequestFile


def get_event_data(event_path: str) -> dict:
    path = Path(event_path)

    if not path.exists():
        raise RuntimeError(f"GitHub event file does not exist: {event_path}")

    return json.loads(path.read_text())


def get_pr_number(event: dict) -> int:
    try:
        return int(event["number"])
    except (KeyError, TypeError, ValueError) as exc:
        raise RuntimeError("Could not determine pull request number.") from exc


def build_diff(
    files: list[PullRequestFile],
    max_files: int,
    max_chars: int,
) -> str:

    selected = files[:max_files]

    sections: list[str] = []

    current_chars = 0

    for file in selected:
        if not file.patch:
            continue

        section = (
            f"\n"
            f"===== FILE: {file.filename} =====\n"
            f"STATUS: {file.status}\n"
            f"ADDITIONS: {file.additions}\n"
            f"DELETIONS: {file.deletions}\n"
            f"\n"
            f"{file.patch}\n"
        )

        if current_chars + len(section) > max_chars:
            remaining = max_chars - current_chars

            if remaining <= 0:
                break

            section = section[:remaining]

        sections.append(section)

        current_chars += len(section)

        if current_chars >= max_chars:
            break

    return "".join(sections)


def get_added_line_positions(
    patch: str,
) -> dict[int, int]:
    """
    Maps NEW FILE line number -> GitHub diff position.

    GitHub's review API expects `position`, which is the number
    of lines down from the first @@ hunk header.
    """

    positions: dict[int, int] = {}

    old_line = None
    new_line = None

    diff_position = 0

    for raw_line in patch.splitlines():
        line = raw_line

        if line.startswith("@@"):
            # Example:
            # @@ -10,5 +10,8 @@
            try:
                header = line.split(" ")[2]
                new_part = header[1:]

                new_line = int(new_part.split(",")[0])
            except (IndexError, ValueError):
                new_line = None

            diff_position += 1
            continue

        if new_line is None:
            continue

        diff_position += 1

        if line.startswith("+++"):
            continue

        if line.startswith("---"):
            continue

        if line.startswith("+"):
            positions[new_line] = diff_position
            new_line += 1

        elif line.startswith("-"):
            # Deleted line.
            pass

        else:
            new_line += 1

    return positions


def build_position_maps(
    files: list[PullRequestFile],
) -> dict[str, dict[int, int]]:

    result: dict[str, dict[int, int]] = {}

    for file in files:
        if not file.patch:
            continue

        result[file.filename] = get_added_line_positions(file.patch)

    return result


def build_review_body(
    summary: str,
    findings_count: int,
) -> str:

    return f"""
            ## 🤖 AI Pull Request Review
            {summary}

            **Findings:** 
            {findings_count}

            > This review was generated automatically by the PR Review Agent using Gemini.
        """


def build_comments(
    findings,
    position_maps: dict[str, dict[int, int]],
) -> list[dict]:

    comments: list[dict] = []

    for finding in findings:
        file_positions = position_maps.get(finding.file)

        if not file_positions:
            continue

        position = file_positions.get(finding.line)

        if position is None:
            # Gemini gave us a line that is not an
            # added line in the diff.
            continue

        body = (
            f"### {finding.severity.upper()}: {finding.title}\n\n{finding.description}"
        )

        if finding.suggestion:
            body += f"\n\n**Suggestion:** {finding.suggestion}"

        comments.append(
            {
                "path": finding.file,
                "position": position,
                "body": body,
            }
        )

    return comments


async def main():

    settings = get_settings()

    if not settings.github_event_path:
        raise RuntimeError("GITHUB_EVENT_PATH is required.")

    event = get_event_data(settings.github_event_path)

    pr_number = get_pr_number(event)

    if "/" not in settings.github_repository:
        raise RuntimeError("GITHUB_REPOSITORY must look like owner/repository.")

    owner, repo = settings.github_repository.split(
        "/",
        maxsplit=1,
    )

    github = GitHubClient(token=settings.github_token)

    try:
        print(f"Reviewing PR #{pr_number} in {owner}/{repo}")

        pr = await github.get_pull_request(
            owner=owner,
            repo=repo,
            number=pr_number,
        )

        files = await github.get_pull_request_files(
            owner=owner,
            repo=repo,
            number=pr_number,
        )

        print(f"Found {len(files)} changed files.")

        if not files:
            print("No changed files. Nothing to review.")
            return

        diff = build_diff(
            files=files,
            max_files=settings.max_files,
            max_chars=settings.max_diff_chars,
        )

        if not diff.strip():
            print("No reviewable patches found.")
            return

        print(f"Sending approximately {len(diff):,} characters to Gemini.")

        reviewer = GeminiReviewer(
            api_key=settings.gemini_api_key,
            model=settings.gemini_model,
        )

        result = await reviewer.review(
            pr_title=pr.title,
            pr_body=pr.body,
            diff=diff,
        )

        print(f"Gemini found {len(result.findings)} potential issues.")

        position_maps = build_position_maps(files)

        comments = build_comments(
            findings=result.findings,
            position_maps=position_maps,
        )

        skipped = len(result.findings) - len(comments)

        if skipped:
            print(
                f"Skipped {skipped} findings because "
                f"their line could not be mapped to "
                f"an added diff line."
            )

        body = build_review_body(
            summary=result.summary,
            findings_count=len(comments),
        )

        await github.create_review(
            owner=owner,
            repo=repo,
            number=pr.number,
            commit_id=pr.head_sha,
            body=body,
            comments=comments,
        )

        print("GitHub review successfully created.")

    finally:
        await github.close()


if __name__ == "__main__":
    import asyncio

    asyncio.run(main())
