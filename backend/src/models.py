from typing import Literal

from pydantic import BaseModel, Field


Severity = Literal["critical", "high", "medium", "low"]


class ReviewFinding(BaseModel):
    file: str = Field(description="Path of the changed file containing the issue.")

    line: int = Field(
        description=(
            "New-file line number where the issue occurs. "
            "Must refer to a changed added line in the PR."
        )
    )

    severity: Severity

    title: str = Field(description="Short title describing the issue.")

    description: str = Field(
        description=("Clear explanation of the bug or problem and why it matters.")
    )

    suggestion: str | None = Field(
        default=None, description="Optional concise suggestion for fixing the issue."
    )


class ReviewResult(BaseModel):
    summary: str = Field(description="Short overall summary of the pull request.")

    findings: list[ReviewFinding] = Field(
        default_factory=list, description="Actionable issues found in the pull request."
    )
