from pathlib import Path


def write_generated_test(
    *,
    workspace_path: str,
    run_id: str,
    content: str,
) -> Path:
    workspace_root = Path(
        workspace_path
    ).resolve()

    if not workspace_root.exists():
        raise FileNotFoundError(
            f"Workspace does not exist: "
            f"{workspace_root}"
        )

    if not workspace_root.is_dir():
        raise NotADirectoryError(
            f"Workspace is not a directory: "
            f"{workspace_root}"
        )

    project_root = (
        workspace_root.parent
    )

    integration_tests_root = (
        project_root
        / "tests"
        / "integration"
    ).resolve()

    if not integration_tests_root.exists():
        raise FileNotFoundError(
            "Integration tests directory "
            f"does not exist: "
            f"{integration_tests_root}"
        )

    generated_tests_root = (
        integration_tests_root
        / ".sdlc_generated"
        / run_id
    ).resolve()

    generated_tests_root.mkdir(
        parents=True,
        exist_ok=True,
    )

    target = (
        generated_tests_root
        / "test_requirement.py"
    ).resolve()

    if (
        generated_tests_root
        not in target.parents
    ):
        raise ValueError(
            "Generated test path escaped "
            "the authorized test directory."
        )

    target.write_text(
        content,
        encoding="utf-8",
    )

    return target

