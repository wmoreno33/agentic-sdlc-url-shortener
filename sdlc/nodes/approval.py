from langgraph.types import interrupt

from sdlc.core.audit import (
    append_audit_event,
    build_engineering_summary,
    build_workflow_metrics,
)
from sdlc.core.governance import (
    evaluate_plan_governance,
)
from sdlc.state.models import SDLCState


def approval_node(
    state: SDLCState,
) -> SDLCState:
    tasks = state.get(
        "tasks",
        [],
    )

    governance_results = (
        evaluate_plan_governance(
            tasks
        )
    )

    governed_tasks = []

    for task in tasks:
        task_id = task.get(
            "id"
        )

        decision = (
            governance_results.get(
                task_id
            )
        )

        if (
            decision is None
            or not decision.requires_approval
        ):
            continue

        governed_tasks.append(
            {
                "id": task_id,
                "title": task.get(
                    "title"
                ),
                "description": task.get(
                    "description"
                ),
                "risk": task.get(
                    "risk"
                ),
                "target_files": task.get(
                    "target_files",
                    [],
                ),
                "governance_reasons": (
                    decision.reasons
                ),
            }
        )

    audit_log = append_audit_event(
        state.get(
            "audit_log",
            [],
        ),
        event="governance_evaluated",
        details={
            "tasks_total": len(
                tasks
            ),
            "governed_tasks": len(
                governed_tasks
            ),
            "governed_task_ids": [
                task.get(
                    "id"
                )
                for task in governed_tasks
            ],
        },
    )

    #
    # No approval required.
    #

    if not governed_tasks:
        approvals = {
            **state.get(
                "approvals",
                {},
            ),
            "implementation": {
                "required": False,
                "approved": True,
                "decision": (
                    "not_required"
                ),
                "task_ids": [],
            },
        }

        audit_log = append_audit_event(
            audit_log,
            event="approval_not_required",
            details={
                "stage": (
                    "implementation"
                ),
                "reason": (
                    "No task triggered "
                    "governance approval "
                    "policies."
                ),
            },
        )

        return {
            **state,
            "approvals": approvals,
            "audit_log": audit_log,
            "status": "implementation",
        }

    #
    # Human approval required.
    #

    audit_log = append_audit_event(
        audit_log,
        event="human_approval_requested",
        details={
            "stage": "implementation",
            "task_ids": [
                task.get(
                    "id"
                )
                for task in governed_tasks
            ],
        },
    )

    approval_response = interrupt(
        {
            "type": (
                "approval_required"
            ),
            "message": (
                "One or more engineering "
                "changes triggered governance "
                "policies and require human "
                "approval before implementation."
            ),
            "tasks": governed_tasks,
            "allowed_responses": [
                "approve",
                "reject",
            ],
        }
    )

    decision = str(
        approval_response
    ).strip().lower()

    approved = (
        decision == "approve"
    )

    task_ids = [
        task.get(
            "id"
        )
        for task in governed_tasks
    ]

    governance_reasons = {
        task.get(
            "id"
        ): task.get(
            "governance_reasons",
            [],
        )
        for task in governed_tasks
    }

    approvals = {
        **state.get(
            "approvals",
            {},
        ),
        "implementation": {
            "required": True,
            "approved": approved,
            "decision": decision,
            "task_ids": task_ids,
            "governance_reasons": (
                governance_reasons
            ),
        },
    }

    artifacts = [
        *state.get(
            "artifacts",
            [],
        ),
        {
            "type": (
                "approval_decision"
            ),
            "stage": (
                "implementation"
            ),
            "decision": decision,
            "approved": approved,
            "task_ids": task_ids,
            "governance_reasons": (
                governance_reasons
            ),
        },
    ]

    audit_log = append_audit_event(
        audit_log,
        event="human_approval_decision",
        details={
            "stage": (
                "implementation"
            ),
            "decision": decision,
            "approved": approved,
            "task_ids": task_ids,
            "governance_reasons": (
                governance_reasons
            ),
        },
    )

    #
    # If approved, continue normally.
    #

    if approved:
        return {
            **state,
            "approvals": approvals,
            "artifacts": artifacts,
            "audit_log": audit_log,
            "status": "implementation",
        }

    #
    # Reject is a terminal safe-stop.
    #

    metrics = build_workflow_metrics(
        tasks=tasks,
        retry_count=state.get(
            "retry_count",
            {},
        ),
        repair_history=state.get(
            "repair_history",
            [],
        ),
        rollback_history=state.get(
            "rollback_history",
            [],
        ),
        approvals=approvals,
        test_results=state.get(
            "test_results",
            {},
        ),
        validation_results=state.get(
            "validation_results",
            {},
        ),
    )

    summary_state = {
        **state,
        "approvals": approvals,
        "artifacts": artifacts,
        "metrics": metrics,
    }

    engineering_summary = (
        build_engineering_summary(
            state=summary_state,
            final_status="blocked",
        )
    )

    audit_log = append_audit_event(
        audit_log,
        event="workflow_blocked",
        details={
            "reason": (
                "Human rejected governed "
                "implementation changes."
            ),
            "metrics": metrics,
        },
    )

    return {
        **state,
        "approvals": approvals,
        "artifacts": artifacts,
        "metrics": metrics,
        "engineering_summary": (
            engineering_summary
        ),
        "audit_log": audit_log,
        "status": "blocked",
    }


def route_after_approval(
    state: SDLCState,
) -> str:
    approval = (
        state.get(
            "approvals",
            {},
        ).get(
            "implementation",
            {},
        )
    )

    if not approval.get(
        "required",
        False,
    ):
        return "implementation"

    if approval.get(
        "approved",
        False,
    ):
        return "implementation"

    return "blocked"