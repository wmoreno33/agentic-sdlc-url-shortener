from pathlib import Path


def create_file_snapshot(
    *,
    workspace_path: str,
    relative_paths: list[str],
) -> dict[str, str]:
    root = Path(
        workspace_path
    ).resolve()

    snapshot: dict[str, str] = {}

    for relative_path in relative_paths:
        target = (
            root / relative_path
        ).resolve()

        if root not in target.parents:
            raise ValueError(
                f"Snapshot target outside workspace: "
                f"{relative_path}"
            )

        if not target.exists():
            raise FileNotFoundError(
                f"Snapshot target does not exist: "
                f"{relative_path}"
            )

        if not target.is_file():
            raise ValueError(
                f"Snapshot target is not a file: "
                f"{relative_path}"
            )

        snapshot[
            relative_path
        ] = target.read_text(
            encoding="utf-8"
        )

    return snapshot


def restore_file_snapshot(
    *,
    workspace_path: str,
    snapshot: dict[str, str],
) -> list[dict]:
    root = Path(
        workspace_path
    ).resolve()

    artifacts: list[dict] = []

    for (
        relative_path,
        content,
    ) in snapshot.items():
        target = (
            root / relative_path
        ).resolve()

        if root not in target.parents:
            raise ValueError(
                f"Rollback target outside workspace: "
                f"{relative_path}"
            )

        target.write_text(
            content,
            encoding="utf-8",
        )

        artifacts.append(
            {
                "type": "rollback_file",
                "path": relative_path,
                "action": "restore",
            }
        )

    return artifacts

