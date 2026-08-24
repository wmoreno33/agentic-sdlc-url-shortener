from typing import Any, Literal, TypedDict


class TaskDefinition(
    TypedDict,
    total=False,
):
    id: str
    title: str
    description: str
    dependencies: list[str]

    risk: Literal[
        "low",
        "medium",
        "high",
    ]

    target_files: list[str]

    status: Literal[
        "pending",
        "completed",
        "failed",
    ]


class AuditEvent(
    TypedDict,
    total=False,
):
    event: str
    timestamp: str
    details: dict[str, Any]


class SDLCState(
    TypedDict,
    total=False,
):
    #
    # Run identity
    #

    run_id: str
    workspace_path: str

    #
    # Requirement
    #

    raw_requirement: str

    normalized_requirement: dict[
        str,
        Any,
    ]

    ambiguities: list[str]
    assumptions: list[str]

    #
    # Repository / architecture
    #

    repository_context: dict[
        str,
        Any,
    ]

    architecture: dict[
        str,
        Any,
    ]

    #
    # Human clarification
    #

    clarification_questions: list[
        str
    ]

    clarification_response: str

    clarification_history: list[
        dict[str, object]
    ]

    #
    # Planning
    #

    tasks: list[
        TaskDefinition
    ]

    completed_tasks: list[str]
    failed_tasks: list[str]

    #
    # Artifacts
    #

    artifacts: list[
        dict[str, Any]
    ]

    #
    # Testing
    #

    test_results: dict[
        str,
        Any,
    ]

    failure_analysis: dict[
        str,
        Any,
    ]

    validation_results: dict[
        str,
        Any,
    ]

    #
    # Risk / governance
    #

    risks: list[
        dict[str, Any]
    ]

    approvals: dict[
        str,
        Any,
    ]

    #
    # Retry / repair
    #

    retry_count: dict[
        str,
        int,
    ]

    repair_snapshot: dict[
        str,
        str,
    ]

    repair_history: list[
        dict[str, Any]
    ]

    #
    # Transactional implementation state
    #

    implementation_snapshot: dict[
        str,
        str,
    ]

    implementation_created_files: list[
        str
    ]

    rollback_history: list[
        dict[str, Any]
    ]

    #
    # Observability
    #

    audit_log: list[
        AuditEvent
    ]

    metrics: dict[
        str,
        Any,
    ]

    engineering_summary: dict[
        str,
        Any,
    ]

    #
    # Controlled demo / simulation
    #

    force_test_failure: bool

    #
    # Workflow status
    #

    status: Literal[
        "created",
        "workspace",
        "requirements",
        "repository_analysis",
        "architecture",
        "planning",
        "approval",
        "implementation",
        "testing",
        "failure_analysis",
        "repair",
        "rollback",
        "validation",
        "blocked",
        "failed",
        "completed",
    ]
