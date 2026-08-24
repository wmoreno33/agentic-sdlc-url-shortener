from dataclasses import dataclass

from sdlc.state.models import (
    TaskDefinition,
)


SENSITIVE_PATH_PATTERNS = (
    "models/",
    "migrations/",
    "security/",
    "auth/",
    "core/database",
)


@dataclass(frozen=True)
class GovernanceDecision:
    requires_approval: bool
    reasons: list[str]


def evaluate_task_governance(
    task: TaskDefinition,
) -> GovernanceDecision:
    reasons: list[str] = []

    #
    # Rule 1:
    # Planner explicitly classified the task
    # as high risk.
    #

    if task.get("risk") == "high":
        reasons.append(
            "Task is classified as high risk."
        )

    #
    # Rule 2:
    # Sensitive repository paths require
    # explicit human approval regardless of
    # the Planner risk classification.
    #

    target_files = task.get(
        "target_files",
        [],
    )

    for target_file in target_files:
        normalized_path = (
            target_file
            .replace("\\", "/")
            .lower()
        )

        if any(
            pattern in normalized_path
            for pattern in (
                SENSITIVE_PATH_PATTERNS
            )
        ):
            reasons.append(
                "Task modifies a sensitive "
                f"repository path: {target_file}"
            )

    #
    # Remove duplicate reasons while
    # preserving their order.
    #

    reasons = list(
        dict.fromkeys(
            reasons
        )
    )

    return GovernanceDecision(
        requires_approval=bool(
            reasons
        ),
        reasons=reasons,
    )


def evaluate_plan_governance(
    tasks: list[TaskDefinition],
) -> dict[str, GovernanceDecision]:
    return {
        task.get(
            "id",
            f"task-{index}",
        ): evaluate_task_governance(
            task
        )
        for index, task in enumerate(
            tasks,
            start=1,
        )
    }

