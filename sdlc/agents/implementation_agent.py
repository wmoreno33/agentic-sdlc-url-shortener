import os
from pathlib import Path
from typing import Literal

from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field


class FileChange(BaseModel):
    path: str
    action: Literal["create", "update"]
    content: str
    reason: str


class ImplementationResult(BaseModel):
    summary: str
    changes: list[FileChange] = Field(
        default_factory=list
    )
    notes: list[str] = Field(
        default_factory=list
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
            f"Target file outside workspace: "
            f"{relative_path}"
        )

    return target


def _read_target_file(
    workspace_path: str,
    relative_path: str,
) -> tuple[str, bool]:
    target = _resolve_target_file(
        workspace_path,
        relative_path,
    )

    if not target.exists():
        return "", False

    if not target.is_file():
        raise ValueError(
            f"Target path is not a file: "
            f"{relative_path}"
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
            f"Unable to read target file "
            f"{relative_path}: {exc}"
        ) from exc

    return content, True


def _clean_code_response(
    content: str,
) -> str:
    content = content.strip()

    # Defensive cleanup in case the model ignores
    # the instruction and returns markdown fences.
    if content.startswith("```"):
        lines = content.splitlines()

        if lines:
            lines = lines[1:]

        if (
            lines
            and lines[-1].strip() == "```"
        ):
            lines = lines[:-1]

        content = "\n".join(lines)

    return content.rstrip() + "\n"


def implement_task(
    workspace_path: str,
    task: dict,
    architecture: dict,
    repository_context: dict,
) -> ImplementationResult:
    target_files = task.get(
        "target_files",
        [],
    )

    if not target_files:
        return ImplementationResult(
            summary=(
                "No implementation performed because "
                "the task has no authorized target files."
            ),
            changes=[],
            notes=[
                "target_files is empty."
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

    for relative_path in target_files:
        current_content, exists = _read_target_file(
            workspace_path=workspace_path,
            relative_path=relative_path,
        )

        action: Literal[
            "create",
            "update",
        ] = (
            "update"
            if exists
            else "create"
        )

        prompt = f"""
You are a senior software engineer implementing exactly ONE planned task.

TASK:
{task}

CURRENT AUTHORIZED FILE:
{relative_path}

FILE STATUS:
{"EXISTS" if exists else "DOES NOT EXIST"}

CURRENT FILE CONTENT:
--- BEGIN FILE ---
{current_content}
--- END FILE ---

Implement ONLY the portion of the task that belongs in this file.

IMPORTANT RULES:

1. You are authorized to modify ONLY:
   {relative_path}

2. Do not implement responsibilities assigned to other target files
   or other tasks.

3. Preserve all unrelated existing code and behavior.

4. Preserve the existing coding style, imports, naming conventions,
   and architecture.

5. Make the smallest correct modification.

6. If this file already exists, return its COMPLETE final contents.

7. If this is a new file, return the COMPLETE contents of the new file.

8. Do NOT return:
   - JSON
   - markdown fences
   - explanations
   - diffs
   - patches
   - commentary
   - file names
   - prefixes such as "Here is the file"

9. Your entire response must be ONLY the final file contents.

10. Do not modify tests unless the current task is explicitly a test task.

11. Do not implement future task responsibilities.

12. If the task cannot be correctly implemented in this file alone,
    preserve the file as much as possible and implement only the
    responsibility belonging to this file.

Return ONLY the complete final contents of:
{relative_path}
"""

        response = llm.invoke(
            prompt
        )

        generated_content = _clean_code_response(
            response.content
        )

        if (
            generated_content.strip()
            == current_content.strip()
        ):
            notes.append(
                f"No change required for "
                f"{relative_path}."
            )
            continue

        changes.append(
            FileChange(
                path=relative_path,
                action=action,
                content=generated_content,
                reason=(
                    f"Implement {task['title']} "
                    f"in {relative_path}."
                ),
            )
        )

    return ImplementationResult(
        summary=(
            f"Implemented task {task['id']}: "
            f"{task['title']}."
        ),
        changes=changes,
        notes=notes,
    )

