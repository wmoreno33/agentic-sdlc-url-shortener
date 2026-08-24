from datetime import UTC, datetime
from typing import Any


def utc_timestamp() -> str:
    return datetime.now(UTC).isoformat()


def create_audit_event(
    *,
    event: str,
    details: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "event": event,
        "timestamp": utc_timestamp(),
        "details": details or {},
    }


def append_audit_event(
    audit_log: list[dict[str, Any]] | None,
    *,
    event: str,
    details: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    return [
        *(audit_log or []),
        create_audit_event(
            event=event,
            details=details,
        ),
    ]


def build_workflow_metrics(
    *,
    tasks: list[dict[str, Any]] | None = None,
    retry_count: dict[str, int] | None = None,
    repair_history: list[dict[str, Any]] | None = None,
    rollback_history: list[dict[str, Any]] | None = None,
    approvals: dict[str, Any] | None = None,
    test_results: dict[str, Any] | None = None,
    validation_results: dict[str, Any] | None = None,
) -> dict[str, Any]:
    tasks = tasks or []
    retry_count = retry_count or {}
    repair_history = repair_history or []
    rollback_history = rollback_history or []
    approvals = approvals or {}
    test_results = test_results or {}
    validation_results = validation_results or {}

    completed_tasks = [
        task
        for task in tasks
        if task.get("status") == "completed"
    ]

    failed_tasks = [
        task
        for task in tasks
        if task.get("status") == "failed"
    ]

    high_risk_tasks = [
        task
        for task in tasks
        if task.get("risk") == "high"
    ]

    implementation_approval = approvals.get(
        "implementation",
        {},
    )

    return {
        "tasks_total": len(tasks),
        "tasks_completed": len(
            completed_tasks
        ),
        "tasks_failed": len(
            failed_tasks
        ),
        "high_risk_tasks": len(
            high_risk_tasks
        ),
        "test_retries": retry_count.get(
            "testing",
            0,
        ),
        "repairs": len(
            repair_history
        ),
        "rollbacks": len(
            rollback_history
        ),
        "human_approvals": (
            1
            if implementation_approval.get(
                "required",
                False,
            )
            else 0
        ),
        "tests_passed": bool(
            test_results.get(
                "passed",
                False,
            )
        ),
        "validation_passed": bool(
            validation_results.get(
                "passed",
                False,
            )
        ),
    }


def build_engineering_summary(
    *,
    state: dict[str, Any],
    final_status: str,
) -> dict[str, Any]:
    tasks = state.get(
        "tasks",
        [],
    )

    artifacts = state.get(
        "artifacts",
        [],
    )

    approvals = state.get(
        "approvals",
        {},
    )

    implementation_approval = approvals.get(
        "implementation",
        {},
    )

    changed_files: list[str] = []

    for artifact in artifacts:
        if artifact.get(
            "type"
        ) != "file_change":
            continue

        path = artifact.get(
            "path"
        )

        if (
            path
            and path not in changed_files
        ):
            changed_files.append(
                path
            )

    completed_task_ids = [
        task.get("id")
        for task in tasks
        if task.get(
            "status"
        ) == "completed"
    ]

    failed_task_ids = [
        task.get("id")
        for task in tasks
        if task.get(
            "status"
        ) == "failed"
    ]

    return {
        "run_id": state.get(
            "run_id"
        ),
        "status": final_status,
        "requirement": state.get(
            "raw_requirement"
        ),
        "requirement_summary": (
            state.get(
                "normalized_requirement",
                {},
            ).get(
                "summary"
            )
        ),
        "tasks": {
            "total": len(tasks),
            "completed": (
                completed_task_ids
            ),
            "failed": (
                failed_task_ids
            ),
        },
        "changes": {
            "files_changed": (
                changed_files
            ),
            "files_changed_count": len(
                changed_files
            ),
        },
        "testing": {
            "passed": (
                state.get(
                    "test_results",
                    {},
                ).get(
                    "passed",
                    False,
                )
            ),
            "retries": (
                state.get(
                    "retry_count",
                    {},
                ).get(
                    "testing",
                    0,
                )
            ),
            "repairs": len(
                state.get(
                    "repair_history",
                    [],
                )
            ),
        },
        "governance": {
            "approval_required": (
                implementation_approval.get(
                    "required",
                    False,
                )
            ),
            "approved": (
                implementation_approval.get(
                    "approved"
                )
            ),
            "decision": (
                implementation_approval.get(
                    "decision"
                )
            ),
            "task_ids": (
                implementation_approval.get(
                    "task_ids",
                    [],
                )
            ),
        },
        "rollback": {
            "performed": bool(
                state.get(
                    "rollback_history",
                    [],
                )
            ),
            "count": len(
                state.get(
                    "rollback_history",
                    [],
                )
            ),
        },
        "metrics": state.get(
            "metrics",
            {},
        ),
    }