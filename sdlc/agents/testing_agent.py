import os
from pathlib import Path

from langchain_openai import ChatOpenAI
from pydantic import BaseModel


class GeneratedTest(BaseModel):
    content: str
    summary: str


def _read_file(
    root: Path,
    relative_path: str,
) -> str:
    target = (
        root / relative_path
    ).resolve()

    if (
        root != target
        and root not in target.parents
    ):
        raise ValueError(
            f"File outside authorized root: "
            f"{relative_path}"
        )

    if not target.exists():
        return (
            f"FILE: {relative_path}\n"
            "STATUS: DOES_NOT_EXIST\n"
        )

    if not target.is_file():
        return (
            f"FILE: {relative_path}\n"
            "STATUS: NOT_A_FILE\n"
        )

    try:
        content = target.read_text(
            encoding="utf-8"
        )

    except (
        UnicodeDecodeError,
        OSError,
    ) as exc:
        raise ValueError(
            f"Unable to read file "
            f"{relative_path}: {exc}"
        ) from exc

    return (
        f"FILE: {relative_path}\n"
        "--- BEGIN FILE ---\n"
        f"{content}\n"
        "--- END FILE ---\n"
    )


def _collect_implementation_context(
    workspace_path: str,
    tasks: list[dict],
) -> str:
    workspace_root = Path(
        workspace_path
    ).resolve()

    paths: list[str] = []

    for task in tasks:
        if (
            task.get("status")
            != "completed"
        ):
            continue

        for path in task.get(
            "target_files",
            [],
        ):
            if path not in paths:
                paths.append(
                    path
                )

    sections = [
        _read_file(
            workspace_root,
            path,
        )
        for path in paths
    ]

    return "\n".join(
        sections
    )


def _collect_test_context(
    workspace_path: str,
) -> str:
    workspace_root = Path(
        workspace_path
    ).resolve()

    project_root = (
        workspace_root.parent
    )

    tests_root = (
        project_root / "tests"
    ).resolve()

    if not tests_root.exists():
        return (
            "TEST CONTEXT:\n"
            "No tests directory found.\n"
        )

    candidate_files = [
        tests_root / "conftest.py",
        tests_root
        / "integration"
        / "test_url_api.py",
    ]

    sections: list[str] = []

    for target in candidate_files:
        if not target.exists():
            continue

        if not target.is_file():
            continue

        try:
            content = target.read_text(
                encoding="utf-8"
            )

        except (
            UnicodeDecodeError,
            OSError,
        ):
            continue

        relative_path = (
            target.relative_to(
                project_root
            )
        )

        sections.append(
            (
                f"FILE: {relative_path}\n"
                "--- BEGIN FILE ---\n"
                f"{content}\n"
                "--- END FILE ---\n"
            )
        )

    if not sections:
        return (
            "TEST CONTEXT:\n"
            "No reusable test files found.\n"
        )

    return "\n".join(
        sections
    )


def _clean_code_response(
    content: str,
) -> str:
    content = content.strip()

    if content.startswith("```"):
        lines = content.splitlines()

        if lines:
            lines = lines[1:]

        if (
            lines
            and lines[-1].strip()
            == "```"
        ):
            lines = lines[:-1]

        content = "\n".join(
            lines
        )

    return (
        content.rstrip()
        + "\n"
    )


def generate_requirement_test(
    *,
    workspace_path: str,
    raw_requirement: str,
    normalized_requirement: dict,
    architecture: dict,
    tasks: list[dict],
) -> GeneratedTest:
    implementation_context = (
        _collect_implementation_context(
            workspace_path=workspace_path,
            tasks=tasks,
        )
    )

    test_context = (
        _collect_test_context(
            workspace_path=workspace_path,
        )
    )

    model = os.getenv(
        "OPENAI_MODEL",
        "gpt-4o-mini",
    )

    llm = ChatOpenAI(
        model=model,
        temperature=0,
        max_tokens=5000,
    )

    prompt = f"""
You are a senior Python test engineer.

Generate ONE pytest integration test file that validates
the implemented engineering requirement.

RAW REQUIREMENT:
{raw_requirement}

NORMALIZED REQUIREMENT:
{normalized_requirement}

ARCHITECTURE:
{architecture}

IMPLEMENTED FILES:
{implementation_context}

EXISTING TEST CONVENTIONS:
{test_context}

The project uses:

- Python
- FastAPI
- pytest
- SQLAlchemy
- FastAPI TestClient
- tests located at the repository root
- application package named app

Your generated test will be executed together with the
existing regression suite.

TESTING RULES:

1. Return ONLY valid Python source code.

2. Do not return markdown fences.

3. Do not return JSON.

4. Do not return explanations.

5. Do not modify application code.

6. Prefer testing behavior through the public API.

7. Follow the existing test conventions shown above.

8. REUSE existing pytest fixtures whenever they are
   available.

9. In particular, if an existing `client` fixture is
   available, use it.

10. Do NOT instantiate a new global TestClient when an
    existing client fixture is available.

11. Do NOT connect directly to the application's persistent
    database.

12. Do NOT depend on `url_shortener.db` or other persistent
    runtime state.

13. Tests must use the same isolated database strategy as
    the existing project tests.

14. Existing API contracts must remain unchanged.

15. Include positive cases.

16. Include important negative cases.

17. Tests must be deterministic.

18. Do not make external network calls.

19. Do not use sleep.

20. Do not depend on test execution order.

21. Do not depend on data created by previous tests.

22. Prefer API-level integration tests.

23. Verify the actual requirement rather than unrelated
    implementation details.

24. Existing regression tests are executed separately.
    Do not duplicate unrelated baseline tests.

25. Do not invent new dependencies.

26. The generated tests must fail if the requirement is
    implemented incorrectly.

27. Match existing endpoint style and fixture usage exactly
    when that information is available.

Return ONLY the complete Python source code for the
requirement-specific pytest test file.
"""

    response = llm.invoke(
        prompt
    )

    if isinstance(
        response.content,
        str,
    ):
        content = response.content

    else:
        content = str(
            response.content
        )

    content = _clean_code_response(
        content
    )

    if not content.strip():
        raise ValueError(
            "Testing Agent returned "
            "empty test content."
        )

    return GeneratedTest(
        content=content,
        summary=(
            "Generated requirement-specific "
            "pytest integration tests."
        ),
    )

