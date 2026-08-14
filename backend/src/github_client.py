from __future__ import annotations

from dataclasses import dataclass

import httpx


GITHUB_API = "https://api.github.com"
GITHUB_API_VERSION = "2026-03-10"


@dataclass
class PullRequestInfo:
    owner: str
    repo: str
    number: int
    title: str
    body: str
    head_sha: str


@dataclass
class PullRequestFile:
    filename: str
    status: str
    additions: int
    deletions: int
    changes: int
    patch: str | None


class GitHubClient:
    def __init__(self, token: str):
        self.client = httpx.AsyncClient(
            base_url=GITHUB_API,
            timeout=60.0,
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": GITHUB_API_VERSION,
            },
        )

    async def close(self):
        await self.client.aclose()

    async def get_pull_request(
        self,
        owner: str,
        repo: str,
        number: int,
    ) -> PullRequestInfo:

        response = await self.client.get(f"/repos/{owner}/{repo}/pulls/{number}")

        response.raise_for_status()

        data = response.json()

        return PullRequestInfo(
            owner=owner,
            repo=repo,
            number=number,
            title=data["title"],
            body=data.get("body") or "",
            head_sha=data["head"]["sha"],
        )

    async def get_pull_request_files(
        self,
        owner: str,
        repo: str,
        number: int,
    ) -> list[PullRequestFile]:

        files: list[PullRequestFile] = []

        page = 1

        while True:
            response = await self.client.get(
                f"/repos/{owner}/{repo}/pulls/{number}/files",
                params={
                    "page": page,
                    "per_page": 100,
                },
            )

            response.raise_for_status()

            data = response.json()

            if not data:
                break

            for item in data:
                files.append(
                    PullRequestFile(
                        filename=item["filename"],
                        status=item["status"],
                        additions=item["additions"],
                        deletions=item["deletions"],
                        changes=item["changes"],
                        patch=item.get("patch"),
                    )
                )

            if len(data) < 100:
                break

            page += 1

        return files

    async def create_review(
        self,
        owner: str,
        repo: str,
        number: int,
        commit_id: str,
        body: str,
        comments: list[dict],
    ):

        payload = {
            "commit_id": commit_id,
            "body": body,
            "event": "COMMENT",
            "comments": comments,
        }

        response = await self.client.post(
            f"/repos/{owner}/{repo}/pulls/{number}/reviews",
            json=payload,
        )

        response.raise_for_status()

        return response.json()
