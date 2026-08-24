import os

from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field


class FailureAnalysis(BaseModel):
    summary: str

    root_causes: list[str] = Field(
        default_factory=list
    )

    affected_files: list[str] = Field(
        default_factory=list
    )

    recommended_actions: list[str] = Field(
        default_factory=list
    )

    retry_recommended: bool = True


def analyze_test_failure(
    *,
    raw_requirement: str,
    architecture: dict,
    tasks: list[dict],
    test_results: dict,
) -> FailureAnalysis:
    model = os.getenv(
        "OPENAI_MODEL",
        "gpt-4o-mini",
    )

    llm = ChatOpenAI(
        model=model,
        temperature=0,
    )

    structured_llm = (
        llm.with_structured_output(
            FailureAnalysis
        )
    )

    authorized_files: list[str] = []

    for task in tasks:
        for path in task.get(
            "target_files",
            [],
        ):
            if path not in authorized_files:
                authorized_files.append(
                    path
                )

    prompt = f"""
You are a senior software engineer analyzing
a failed automated test run.

Your job is to identify the likely root cause
and the smallest set of source files that should
be repaired.

ENGINEERING REQUIREMENT:
{raw_requirement}

ARCHITECTURE:
{architecture}

IMPLEMENTATION TASKS:
{tasks}

AUTHORIZED SOURCE FILES:
{authorized_files}

TEST RESULTS:
{test_results}

RULES:

1. Analyze the actual pytest failures.

2. Distinguish implementation defects from
   test infrastructure defects.

3. affected_files MUST contain only files from
   AUTHORIZED SOURCE FILES.

4. Never propose modifying generated tests simply
   to make a failing implementation pass.

5. Do not weaken assertions.

6. Do not remove tests.

7. Prefer the smallest possible repair.

8. If a traceback identifies an exact source file,
   use that evidence.

9. Preserve existing behavior unless the requirement
   explicitly changes it.

10. Regression failures are evidence that the
    implementation may have broken existing behavior.

11. retry_recommended should be false only when
    the failure cannot reasonably be repaired within
    the authorized implementation scope.

12. Do not invent files.

Return a concise failure analysis.
"""

    return structured_llm.invoke(
        prompt
    )
