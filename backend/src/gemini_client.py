from google import genai
from google.genai import types

from .models import ReviewResult


SYSTEM_PROMPT = """
You are an expert senior software engineer performing a GitHub Pull Request review.

Your job is to find REAL, actionable problems in the supplied pull request.

Focus on:

1. Bugs
2. Incorrect logic
3. Security vulnerabilities
4. Authentication/authorization problems
5. Data validation problems
6. SQL/database problems
7. Race conditions
8. Async/sync mistakes
9. Resource leaks
10. Error handling problems
11. Incorrect API usage
12. Serious performance problems
13. Breaking changes
14. Incorrect edge-case handling

Do NOT report:

- formatting preferences
- naming preferences
- subjective style preferences
- trivial refactoring suggestions
- issues unrelated to the changed code
- speculative problems without evidence

Only report an issue when you have strong evidence from the supplied code.

IMPORTANT:

- Only report issues that occur on ADDED lines in the PR.
- The `line` field must be a NEW FILE line number.
- The line must correspond to an added line from the supplied diff.
- Never report a line from deleted code.
- Never invent a line number.
- Keep descriptions concise.
- Prefer fewer high-quality findings over many weak findings.

Severity definitions:

critical:
Immediate severe security/data-loss/system failure issue.

high:
Likely production bug, security vulnerability, or major correctness issue.

medium:
Meaningful bug or reliability issue that should be fixed.

low:
Minor but legitimate correctness/reliability issue.

For every finding provide:

- file
- line
- severity
- title
- description
- optional suggestion

Return an empty findings list when there are no actionable issues.
"""


class GeminiReviewer:
    def __init__(
        self,
        api_key: str,
        model: str,
    ):
        self.client = genai.Client(api_key=api_key)

        self.model = model

    async def review(
        self,
        pr_title: str,
        pr_body: str,
        diff: str,
    ) -> ReviewResult:

        prompt = f"""
            Review the following GitHub Pull Request.

            PR TITLE:
            {pr_title}

            PR DESCRIPTION:
            {pr_body}

            PULL REQUEST DIFF:
            {diff}

            Remember:

            Only comment on added lines.
            Use exact file paths.
            Use exact NEW file line numbers.
            Do not invent lines.
            Do not report subjective style issues.
        """
        response = await self.client.aio.models.generate_content(
            model=self.model,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPT,
                temperature=0.1,
                response_mime_type="application/json",
                response_schema=ReviewResult,
            ),
        )

        if response.parsed is not None:
            return response.parsed

        if response.text:
            return ReviewResult.model_validate_json(
                response.text
            )

        raise RuntimeError(
            "Gemini returned an empty response."
        )