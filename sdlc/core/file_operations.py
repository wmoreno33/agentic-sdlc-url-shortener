from pathlib import Path, PurePosixPath

from sdlc.agents.implementation_agent import (
    FileChange,
)


#
# Paths that the autonomous implementation layer
# must never modify.
#
# Human approval does NOT override these rules.
#

PROHIBITED_EXACT_PATHS = {
    ".env",
}

PROHIBITED_PATH_PARTS = {
    ".git",
    ".venv",
    "__pycache__",
    "secrets",
}

PROHIBITED_FILE_SUFFIXES = {
    ".pem",
    ".key",
}


def normalize_relative_path(
    relative_path: str,
) -> str:
    """
    Normalize a repository-relative path to a
    predictable POSIX representation.

    Examples:

        services\\url_service.py
        ->
        services/url_service.py
    """

    normalized = (
        relative_path
        .replace("\\", "/")
        .strip()
    )

    while normalized.startswith("./"):
        normalized = normalized[2:]

    return normalized


def validate_concrete_file_path(
    relative_path: str,
) -> None:
    """
    Ensure the Planner/Agent provided a concrete
    file path rather than a directory.

    Examples rejected:

        migrations/
        services/
        tests/

    Examples accepted:

        migrations/versions/add_description.py
        services/url_service.py
    """

    normalized = normalize_relative_path(
        relative_path
    )

    if not normalized:
        raise ValueError(
            "File path cannot be empty."
        )

    if normalized.endswith("/"):
        raise ValueError(
            "Write target must be a concrete file, "
            f"not a directory: {relative_path}"
        )

    path = PurePosixPath(
        normalized
    )

    if path.name in {
        "",
        ".",
        "..",
    }:
        raise ValueError(
            "Write target must identify a concrete "
            f"file: {relative_path}"
        )


def validate_write_policy(
    relative_path: str,
) -> None:
    """
    Apply deterministic write-security policies.

    These policies cannot be bypassed by:
    - Planner
    - Implementation Agent
    - Human approval

    Approval controls whether a governed change
    may proceed.

    Write policy controls whether the autonomous
    system is technically allowed to write the
    target at all.
    """

    normalized = normalize_relative_path(
        relative_path
    )

    validate_concrete_file_path(
        normalized
    )

    path = PurePosixPath(
        normalized
    )

    lower_path = normalized.lower()

    #
    # Exact protected files.
    #

    if lower_path in PROHIBITED_EXACT_PATHS:
        raise PermissionError(
            "Write policy blocks protected file: "
            f"{relative_path}"
        )

    #
    # Protect .env variants:
    #
    # .env
    # .env.local
    # .env.production
    #

    if (
        path.name.lower() == ".env"
        or path.name.lower().startswith(
            ".env."
        )
    ):
        raise PermissionError(
            "Write policy blocks environment "
            f"configuration file: {relative_path}"
        )

    #
    # Protected path components.
    #

    lower_parts = {
        part.lower()
        for part in path.parts
    }

    prohibited_parts = (
        lower_parts
        & PROHIBITED_PATH_PARTS
    )

    if prohibited_parts:
        blocked_part = sorted(
            prohibited_parts
        )[0]

        raise PermissionError(
            "Write policy blocks protected "
            f"path component '{blocked_part}' "
            f"in: {relative_path}"
        )

    #
    # Secret/private-key files.
    #

    if (
        path.suffix.lower()
        in PROHIBITED_FILE_SUFFIXES
    ):
        raise PermissionError(
            "Write policy blocks sensitive "
            f"file type: {relative_path}"
        )


def resolve_workspace_file(
    *,
    workspace_path: str,
    relative_path: str,
) -> Path:
    """
    Resolve a repository-relative target and
    guarantee that it remains inside workspace.
    """

    root = Path(
        workspace_path
    ).resolve()

    normalized = normalize_relative_path(
        relative_path
    )

    target = (
        root
        / normalized
    ).resolve()

    if (
        target != root
        and root not in target.parents
    ):
        raise ValueError(
            "Path escapes workspace: "
            f"{relative_path}"
        )

    return target


def validate_task_target_files(
    *,
    workspace_path: str,
    target_files: list[str],
) -> list[str]:
    """
    Validate Planner target_files before any
    implementation begins.

    This catches invalid planning such as:

        migrations/

    before the Implementation Agent generates
    file content.
    """

    validated: list[str] = []

    for relative_path in target_files:
        normalized = normalize_relative_path(
            relative_path
        )

        validate_write_policy(
            normalized
        )

        resolve_workspace_file(
            workspace_path=workspace_path,
            relative_path=normalized,
        )

        if normalized not in validated:
            validated.append(
                normalized
            )

    return validated


def validate_task_changes(
    *,
    workspace_path: str,
    task: dict,
    changes: list[FileChange],
) -> None:
    """
    Verify that Implementation Agent output stays
    within the exact Planner-authorized scope.

    Deterministic enforcement:
    - only Planner target_files
    - concrete file targets
    - write policy
    - inside workspace
    - supported actions only
    """

    authorized_files = {
        normalize_relative_path(
            path
        )
        for path in task.get(
            "target_files",
            [],
        )
    }

    #
    # Planner targets themselves must also pass
    # policy validation.
    #

    validate_task_target_files(
        workspace_path=workspace_path,
        target_files=list(
            authorized_files
        ),
    )

    for change in changes:
        relative_path = (
            normalize_relative_path(
                change.path
            )
        )

        if (
            relative_path
            not in authorized_files
        ):
            raise PermissionError(
                "Implementation Agent attempted "
                "to modify a file outside Planner "
                "scope: "
                f"{relative_path}"
            )

        validate_write_policy(
            relative_path
        )

        resolve_workspace_file(
            workspace_path=workspace_path,
            relative_path=relative_path,
        )

        if change.action not in {
            "create",
            "update",
        }:
            raise ValueError(
                "Unsupported file operation "
                f"'{change.action}' for "
                f"{relative_path}"
            )

        if not isinstance(
            change.content,
            str,
        ):
            raise ValueError(
                "File content must be text for "
                f"{relative_path}"
            )


def apply_changes(
    *,
    workspace_path: str,
    changes: list[FileChange],
) -> list[dict]:
    """
    Apply previously validated FileChange objects.

    This function re-validates critical filesystem
    safety rules rather than trusting callers.
    """

    artifacts: list[dict] = []

    for change in changes:
        relative_path = (
            normalize_relative_path(
                change.path
            )
        )

        validate_write_policy(
            relative_path
        )

        target = resolve_workspace_file(
            workspace_path=workspace_path,
            relative_path=relative_path,
        )

        if change.action == "create":
            if target.exists():
                raise FileExistsError(
                    "Create operation cannot "
                    "overwrite existing path: "
                    f"{relative_path}"
                )

            target.parent.mkdir(
                parents=True,
                exist_ok=True,
            )

        elif change.action == "update":
            if not target.exists():
                raise FileNotFoundError(
                    "Update operation requires "
                    "an existing file: "
                    f"{relative_path}"
                )

            if not target.is_file():
                raise ValueError(
                    "Update target is not a file: "
                    f"{relative_path}"
                )

        else:
            raise ValueError(
                "Unsupported file operation: "
                f"{change.action}"
            )

        target.write_text(
            change.content,
            encoding="utf-8",
        )

        artifacts.append(
            {
                "type": "file_change",
                "path": relative_path,
                "action": change.action,
                "reason": change.reason,
            }
        )

    return artifacts

