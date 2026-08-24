import os
from pathlib import Path

from langchain_openai import ChatOpenAI

from sdlc.agents.implementation_agent import (
    FileChange,
    ImplementationResult,
)


def _resolve_target_file(
    workspace_path: str,
    relative_path: str,
) -> Path:
    root = Path(
        workspace_path
    ).resolve()

    target = (
        root / relative_path
    ).resolve()

    if root not in target.parents:
        raise ValueError(
            f"Repair target outside workspace: "
            f"{relative_path}"
        )

    return target


def _read_target_file(
    workspace_path: str,
    relative_path: str,
) -> str:
    target = _resolve_target_file(
        workspace_path,
        relative_path,
    )

    if not target.exists():
        raise FileNotFoundError(
            f"Repair target does not exist: "
            f"{relative_path}"
        )

    if not target.is_file():
        raise ValueError(
            f"Repair target is not a file: "
            f"{relative_path}"
        )

    try:
        return target.read_text(
            encoding="utf-8"
        )

    except (
        UnicodeDecodeError,
        OSError,
    ) as exc:
        raise ValueError(
            f"Unable to read repair target "
            f"{relative_path}: {exc}"
        ) from exc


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


def repair_files(
    *,
    workspace_path: str,
    raw_requirement: str,
    architecture: dict,
    failure_analysis: dict,
    test_results: dict,
    allowed_files: list[str],
) -> ImplementationResult:
    if not allowed_files:
        return ImplementationResult(
            summary=(
                "No repair performed because "
                "no authorized files were provided."
            ),
            changes=[],
            notes=[
                "allowed_files is empty."
            ],
        )

    model = os.getenv(
        "OPENAI_MODEL",
        "gpt-4o-mini",
    )

    llm = ChatOpenAI(
        model=model,
        temperature=0,
        max_tokens=8000,
    )

    changes: list[FileChange] = []
    notes: list[str] = []

    for relative_path in allowed_files:
        current_content = (
            _read_target_file(
                workspace_path=workspace_path,
                relative_path=relative_path,
            )
        )

        prompt = f"""
You are a senior software engineer repairing
a failed implementation.

ENGINEERING REQUIREMENT:
{raw_requirement}

ARCHITECTURE:
{architecture}

FAILURE ANALYSIS:
{failure_analysis}

PYTEST RESULTS:
{test_results}

AUTHORIZED FILE:
{relative_path}

CURRENT FILE CONTENT:
--- BEGIN FILE ---
{current_content}
--- END FILE ---

Repair ONLY the defect that belongs in this file.

RULES:

1. You are authorized to modify ONLY:
   {relative_path}

2. Return the COMPLETE final contents of this file.

3. Do not return a diff.

4. Do not return JSON.

5. Do not return markdown fences.

6. Do not return explanations.

7. Preserve unrelated existing behavior.

8. Do not weaken tests.

9. Do not delete functionality simply to
   make tests pass.

10. Fix the root cause described by the
    failure analysis.

11. Preserve existing API contracts unless
    the requirement explicitly changes them.

12. Make the smallest correct repair.

13. Do not implement unrelated improvements.

14. Do not modify test files.

Return ONLY the complete final source code for:
{relative_path}
"""

        response = llm.invoke(
            prompt
        )

        if isinstance(
            response.content,
            str,
        ):
            generated_content = (
                response.content
            )
        else:
            generated_content = str(
                response.content
            )

        generated_content = (
            _clean_code_response(
                generated_content
            )
        )

        if (
            generated_content.strip()
            == current_content.strip()
        ):
            notes.append(
                f"No repair required for "
                f"{relative_path}."
            )
            continue

        changes.append(
            FileChange(
                path=relative_path,
                action="update",
                content=generated_content,
                reason=(
                    "Repair implementation after "
                    "failed automated tests."
                ),
            )
        )

    return ImplementationResult(
        summary=(
            "Generated repair for failed "
            "implementation."
        ),
        changes=changes,
        notes=notes,
    )
