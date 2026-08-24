from pathlib import Path

from sdlc.core.audit import (
    append_audit_event,
)
from sdlc.state.models import (
    SDLCState,
)


def workspace_node(
    state: SDLCState,
) -> SDLCState:
    workspace_path = state.get(
        "workspace_path",
        "",
    ).strip()

    if not workspace_path:
        raise ValueError(
            "workspace_path is required"
        )

    workspace = Path(
        workspace_path
    ).resolve()

    if not workspace.exists():
        raise ValueError(
            "Workspace does not exist: "
            f"{workspace}"
        )

    if not workspace.is_dir():
        raise ValueError(
            "Workspace must be a directory: "
            f"{workspace}"
        )

    audit_log = append_audit_event(
        state.get(
            "audit_log",
            [],
        ),
        event="workflow_started",
        details={
            "run_id": state.get(
                "run_id"
            ),
            "workspace_path": str(
                workspace
            ),
        },
    )

    audit_log = append_audit_event(
        audit_log,
        event="workspace_validated",
        details={
            "workspace_path": str(
                workspace
            ),
        },
    )

    return {
        **state,
        "workspace_path": str(
            workspace
        ),
        "audit_log": audit_log,
        "status": "requirements",
    }