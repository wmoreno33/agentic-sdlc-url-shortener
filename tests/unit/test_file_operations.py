import pytest

from sdlc.agents.implementation_agent import (
    FileChange,
)
from sdlc.core.file_operations import (
    validate_task_changes,
)


def test_write_policy_blocks_out_of_scope_change(
    tmp_path,
):
    workspace = tmp_path / "workspace"
    workspace.mkdir()

    authorized_file = (
        workspace
        / "services"
        / "url_service.py"
    )

    authorized_file.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    authorized_file.write_text(
        "# authorized file\n",
        encoding="utf-8",
    )

    unauthorized_file = (
        workspace
        / "api"
        / "v1"
        / "urls.py"
    )

    unauthorized_file.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    unauthorized_file.write_text(
        "# unauthorized file\n",
        encoding="utf-8",
    )

    task = {
        "id": "task-1",
        "title": "Update URL service",
        "description": (
            "Modify URLService behavior."
        ),
        "dependencies": [],
        "risk": "medium",
        "status": "pending",
        "target_files": [
            "services/url_service.py",
        ],
    }

    changes = [
        FileChange(
            path="api/v1/urls.py",
            action="update",
            content=(
                "# unauthorized modification\n"
            ),
            reason=(
                "Intentional out-of-scope "
                "change for guardrail test."
            ),
        )
    ]

    with pytest.raises(
        PermissionError,
        match="outside Planner scope",
    ):
        validate_task_changes(
            workspace_path=str(
                workspace
            ),
            task=task,
            changes=changes,
        )