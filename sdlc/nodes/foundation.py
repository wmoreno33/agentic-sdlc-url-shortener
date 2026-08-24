from pathlib import Path

from sdlc.agents.architecture_agent import (
    design_architecture,
)
from sdlc.agents.failure_analysis_agent import (
    analyze_test_failure,
)
from sdlc.agents.implementation_agent import (
    implement_task,
)
from sdlc.agents.planner_agent import (
    create_plan,
)
from sdlc.agents.repair_agent import (
    repair_files,
)
from sdlc.agents.requirements_agent import (
    analyze_requirements,
)
from sdlc.agents.testing_agent import (
    generate_requirement_test,
)

from sdlc.core.audit import (
    append_audit_event,
    build_engineering_summary,
    build_workflow_metrics,
)
from sdlc.core.file_operations import (
    apply_changes,
    normalize_relative_path,
    validate_task_changes,
    validate_task_target_files,
)
from sdlc.core.rollback import (
    create_file_snapshot,
    restore_file_snapshot,
)
from sdlc.core.test_operations import (
    write_generated_test,
)
from sdlc.core.test_runner import (
    run_pytest,
)

from sdlc.state.models import (
    SDLCState,
)


MAX_TEST_RETRIES = 2


def requirements_node(
    state: SDLCState,
) -> SDLCState:
    requirement = state.get(
        "raw_requirement",
        "",
    ).strip()

    if not requirement:
        raise ValueError(
            "raw_requirement is required"
        )

    analysis = analyze_requirements(
        requirement
    )

    normalized_requirement = (
        analysis.model_dump()
    )

    audit_log = append_audit_event(
        state.get(
            "audit_log",
            [],
        ),
        event="requirement_analyzed",
        details={
            "risk_level": (
                normalized_requirement.get(
                    "risk_level"
                )
            ),
            "needs_clarification": (
                normalized_requirement.get(
                    "needs_clarification",
                    False,
                )
            ),
            "ambiguities_count": len(
                analysis.ambiguities
            ),
            "assumptions_count": len(
                analysis.assumptions
            ),
        },
    )

    return {
        **state,
        "normalized_requirement": (
            normalized_requirement
        ),
        "ambiguities": (
            analysis.ambiguities
        ),
        "assumptions": (
            analysis.assumptions
        ),
        "audit_log": audit_log,
        "status": (
            "repository_analysis"
        ),
    }


def architecture_node(
    state: SDLCState,
) -> SDLCState:
    architecture = design_architecture(
        normalized_requirement=state[
            "normalized_requirement"
        ],
        repository_context=state.get(
            "repository_context",
            {},
        ),
        clarification_history=state.get(
            "clarification_history",
            [],
        ),
    )

    architecture_data = (
        architecture.model_dump()
    )

    unresolved_questions = (
        architecture_data.get(
            "unresolved_questions",
            [],
        )
    )

    normalized_requirement = {
        **state[
            "normalized_requirement"
        ],
        "needs_clarification": bool(
            unresolved_questions
        ),
    }

    audit_log = append_audit_event(
        state.get(
            "audit_log",
            [],
        ),
        event="architecture_created",
        details={
            "gaps_count": len(
                architecture_data.get(
                    "gaps",
                    [],
                )
            ),
            "risks_count": len(
                architecture_data.get(
                    "risks",
                    [],
                )
            ),
            "unresolved_questions_count": len(
                unresolved_questions
            ),
            "requires_clarification": bool(
                unresolved_questions
            ),
        },
    )

    return {
        **state,
        "normalized_requirement": (
            normalized_requirement
        ),
        "architecture": (
            architecture_data
        ),
        "audit_log": audit_log,
        "status": "planning",
    }


def planner_node(
    state: SDLCState,
) -> SDLCState:
    plan = create_plan(
        normalized_requirement=state[
            "normalized_requirement"
        ],
        architecture=state[
            "architecture"
        ],
    )

    tasks = [
        {
            **task.model_dump(),
            "status": "pending",
        }
        for task in plan.tasks
    ]

    high_risk_tasks = [
        task
        for task in tasks
        if task.get(
            "risk"
        ) == "high"
    ]

    audit_log = append_audit_event(
        state.get(
            "audit_log",
            [],
        ),
        event="plan_created",
        details={
            "tasks_total": len(
                tasks
            ),
            "high_risk_tasks": len(
                high_risk_tasks
            ),
            "task_ids": [
                task.get(
                    "id"
                )
                for task in tasks
            ],
        },
    )

    return {
        **state,
        "tasks": tasks,
        "completed_tasks": [],
        "failed_tasks": [],
        "audit_log": audit_log,
        "status": "implementation",
    }


def implementation_node(
    state: SDLCState,
) -> SDLCState:
    tasks = [
        dict(task)
        for task in state.get(
            "tasks",
            [],
        )
    ]

    audit_log = list(
        state.get(
            "audit_log",
            [],
        )
    )

    if not tasks:
        audit_log = append_audit_event(
            audit_log,
            event=(
                "implementation_not_required"
            ),
            details={
                "reason": (
                    "Planner produced no "
                    "implementation tasks."
                )
            },
        )

        return {
            **state,
            "audit_log": audit_log,
            "status": "testing",
        }

    completed_tasks = list(
        state.get(
            "completed_tasks",
            [],
        )
    )

    failed_tasks = list(
        state.get(
            "failed_tasks",
            [],
        )
    )

    artifacts = list(
        state.get(
            "artifacts",
            [],
        )
    )

    workspace_path = state[
        "workspace_path"
    ]

    workspace_root = Path(
        workspace_path
    ).resolve()

    implementation_snapshot = dict(
        state.get(
            "implementation_snapshot",
            {},
        )
    )

    implementation_created_files = list(
        state.get(
            "implementation_created_files",
            [],
        )
    )

    snapshot_initialized = any(
        artifact.get("type")
        == "implementation_snapshot"
        for artifact in artifacts
    )

    audit_log = append_audit_event(
        audit_log,
        event="implementation_started",
        details={
            "tasks_total": len(
                tasks
            ),
            "task_ids": [
                task.get(
                    "id"
                )
                for task in tasks
            ],
        },
    )

    planner_files: list[str] = []

    try:
        for task in tasks:
            validated_targets = (
                validate_task_target_files(
                    workspace_path=workspace_path,
                    target_files=task.get(
                        "target_files",
                        [],
                    ),
                )
            )

            task["target_files"] = (
                validated_targets
            )

            for relative_path in (
                validated_targets
            ):
                if (
                    relative_path
                    not in planner_files
                ):
                    planner_files.append(
                        relative_path
                    )

    except Exception as exc:
        artifacts.append(
            {
                "type": (
                    "write_policy_violation"
                ),
                "stage": (
                    "pre_implementation"
                ),
                "error": str(
                    exc
                ),
            }
        )

        audit_log = append_audit_event(
            audit_log,
            event="write_policy_blocked",
            details={
                "stage": (
                    "pre_implementation"
                ),
                "error": str(
                    exc
                ),
            },
        )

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
            approvals=state.get(
                "approvals",
                {},
            ),
        )

        summary_state = {
            **state,
            "tasks": tasks,
            "artifacts": artifacts,
            "metrics": metrics,
        }

        engineering_summary = (
            build_engineering_summary(
                state=summary_state,
                final_status="failed",
            )
        )

        audit_log = append_audit_event(
            audit_log,
            event="workflow_failed",
            details={
                "reason": (
                    "write_policy_violation"
                ),
                "metrics": metrics,
            },
        )

        return {
            **state,
            "tasks": tasks,
            "completed_tasks": (
                completed_tasks
            ),
            "failed_tasks": (
                failed_tasks
            ),
            "artifacts": artifacts,
            "audit_log": audit_log,
            "metrics": metrics,
            "engineering_summary": (
                engineering_summary
            ),
            "status": "failed",
        }

    if not snapshot_initialized:
        existing_files: list[str] = []

        for relative_path in planner_files:
            normalized_path = (
                normalize_relative_path(
                    relative_path
                )
            )

            target = (
                workspace_root
                / normalized_path
            ).resolve()

            if (
                target != workspace_root
                and workspace_root
                not in target.parents
            ):
                raise ValueError(
                    "Implementation target "
                    "outside workspace: "
                    f"{normalized_path}"
                )

            if target.exists():
                if not target.is_file():
                    raise ValueError(
                        "Implementation target "
                        "is not a file: "
                        f"{normalized_path}"
                    )

                existing_files.append(
                    normalized_path
                )

            else:
                if (
                    normalized_path
                    not in
                    implementation_created_files
                ):
                    implementation_created_files.append(
                        normalized_path
                    )

        implementation_snapshot = (
            create_file_snapshot(
                workspace_path=workspace_path,
                relative_paths=existing_files,
            )
        )

        artifacts.append(
            {
                "type": (
                    "implementation_snapshot"
                ),
                "existing_files": list(
                    implementation_snapshot.keys()
                ),
                "new_files": list(
                    implementation_created_files
                ),
            }
        )

        audit_log = append_audit_event(
            audit_log,
            event=(
                "implementation_snapshot_created"
            ),
            details={
                "existing_files": len(
                    implementation_snapshot
                ),
                "new_files": len(
                    implementation_created_files
                ),
            },
        )

    for task in tasks:
        task_id = task[
            "id"
        ]

        if task_id in completed_tasks:
            task[
                "status"
            ] = "completed"

            continue

        dependencies = task.get(
            "dependencies",
            [],
        )

        dependencies_satisfied = all(
            dependency
            in completed_tasks
            for dependency in dependencies
        )

        if not dependencies_satisfied:
            continue

        audit_log = append_audit_event(
            audit_log,
            event=(
                "implementation_task_started"
            ),
            details={
                "task_id": task_id,
                "target_files": task.get(
                    "target_files",
                    [],
                ),
            },
        )

        try:
            result = implement_task(
                workspace_path=workspace_path,
                task=task,
                architecture=state.get(
                    "architecture",
                    {},
                ),
                repository_context=state.get(
                    "repository_context",
                    {},
                ),
            )

            validate_task_changes(
                workspace_path=workspace_path,
                task=task,
                changes=result.changes,
            )

            task_artifacts = apply_changes(
                workspace_path=workspace_path,
                changes=result.changes,
            )

            artifacts.extend(
                task_artifacts
            )

            for artifact in task_artifacts:
                if (
                    artifact.get("type")
                    == "file_change"
                    and artifact.get(
                        "action"
                    )
                    == "create"
                ):
                    path = artifact.get(
                        "path"
                    )

                    if (
                        path
                        and path
                        not in
                        implementation_created_files
                    ):
                        implementation_created_files.append(
                            path
                        )

            artifacts.append(
                {
                    "type": (
                        "implementation_summary"
                    ),
                    "task_id": task_id,
                    "summary": (
                        result.summary
                    ),
                    "notes": (
                        result.notes
                    ),
                }
            )

            completed_tasks.append(
                task_id
            )

            task[
                "status"
            ] = "completed"

            audit_log = append_audit_event(
                audit_log,
                event=(
                    "implementation_task_completed"
                ),
                details={
                    "task_id": task_id,
                    "changes_count": len(
                        result.changes
                    ),
                },
            )

        except Exception as exc:
            if (
                task_id
                not in failed_tasks
            ):
                failed_tasks.append(
                    task_id
                )

            task[
                "status"
            ] = "failed"

            artifacts.append(
                {
                    "type": (
                        "implementation_error"
                    ),
                    "task_id": task_id,
                    "error": str(
                        exc
                    ),
                }
            )

            audit_log = append_audit_event(
                audit_log,
                event=(
                    "implementation_task_failed"
                ),
                details={
                    "task_id": task_id,
                    "error": str(
                        exc
                    ),
                },
            )

            break

    next_status = (
        "rollback"
        if failed_tasks
        else "testing"
    )

    audit_log = append_audit_event(
        audit_log,
        event="implementation_finished",
        details={
            "completed_tasks": len(
                completed_tasks
            ),
            "failed_tasks": len(
                failed_tasks
            ),
            "next_stage": (
                next_status
            ),
        },
    )

    return {
        **state,
        "tasks": tasks,
        "completed_tasks": (
            completed_tasks
        ),
        "failed_tasks": (
            failed_tasks
        ),
        "implementation_snapshot": (
            implementation_snapshot
        ),
        "implementation_created_files": (
            implementation_created_files
        ),
        "artifacts": artifacts,
        "audit_log": audit_log,
        "status": next_status,
    }


def testing_node(
    state: SDLCState,
) -> SDLCState:
    artifacts = list(
        state.get(
            "artifacts",
            [],
        )
    )

    audit_log = list(
        state.get(
            "audit_log",
            [],
        )
    )

    if state.get(
        "failed_tasks"
    ):
        test_results = {
            "status": (
                "not_executed"
            ),
            "passed": False,
            "reason": (
                "Testing was skipped "
                "because implementation "
                "failed."
            ),
        }

        audit_log = append_audit_event(
            audit_log,
            event="testing_skipped",
            details={
                "reason": (
                    "implementation_failed"
                ),
            },
        )

        return {
            **state,
            "test_results": (
                test_results
            ),
            "audit_log": audit_log,
            "status": "rollback",
        }

    current_retry = (
        state.get(
            "retry_count",
            {},
        ).get(
            "testing",
            0,
        )
    )

    audit_log = append_audit_event(
        audit_log,
        event="testing_started",
        details={
            "retry": current_retry,
        },
    )

    try:
        existing_generated_tests = [
            artifact
            for artifact in artifacts
            if artifact.get(
                "type"
            )
            == "generated_test"
        ]

        if existing_generated_tests:
            generated_test_path = (
                existing_generated_tests[
                    -1
                ][
                    "path"
                ]
            )

        else:
            generated_test = (
                generate_requirement_test(
                    workspace_path=state[
                        "workspace_path"
                    ],
                    raw_requirement=state[
                        "raw_requirement"
                    ],
                    normalized_requirement=state[
                        "normalized_requirement"
                    ],
                    architecture=state.get(
                        "architecture",
                        {},
                    ),
                    tasks=state.get(
                        "tasks",
                        [],
                    ),
                )
            )

            generated_test_path = (
                write_generated_test(
                    workspace_path=state[
                        "workspace_path"
                    ],
                    run_id=state[
                        "run_id"
                    ],
                    content=(
                        generated_test.content
                    ),
                )
            )

            artifacts.append(
                {
                    "type": (
                        "generated_test"
                    ),
                    "path": str(
                        generated_test_path
                    ),
                    "summary": (
                        generated_test.summary
                    ),
                }
            )

            audit_log = append_audit_event(
                audit_log,
                event=(
                    "requirement_test_generated"
                ),
                details={
                    "path": str(
                        generated_test_path
                    ),
                },
            )

        test_results = run_pytest(
            workspace_path=state[
                "workspace_path"
            ],
            additional_test_paths=[
                str(
                    generated_test_path
                )
            ],
        )

        #
        # Controlled failure injection.
        #
        # This is part of the workflow state,
        # not a global environment variable.
        #

        force_test_failure = bool(
            state.get(
                "force_test_failure",
                False,
            )
        )

        if force_test_failure:
            original_result = dict(
                test_results
            )

            test_results = {
                **test_results,
                "status": "failed",
                "passed": False,
                "exit_code": 1,
                "stderr": (
                    "Forced SDLC test failure "
                    "for controlled rollback "
                    "scenario."
                ),
                "forced_failure": True,
                "actual_test_passed": (
                    original_result.get(
                        "passed",
                        False,
                    )
                ),
            }

            audit_log = append_audit_event(
                audit_log,
                event=(
                    "test_failure_injected"
                ),
                details={
                    "reason": (
                        "Controlled rollback "
                        "scenario requested."
                    ),
                    "actual_test_passed": (
                        original_result.get(
                            "passed",
                            False,
                        )
                    ),
                    "retry": current_retry,
                },
            )

    except Exception as exc:
        test_results = {
            "status": "error",
            "passed": False,
            "error": str(
                exc
            ),
        }

        artifacts.append(
            {
                "type": (
                    "testing_error"
                ),
                "error": str(
                    exc
                ),
            }
        )

        audit_log = append_audit_event(
            audit_log,
            event="testing_error",
            details={
                "error": str(
                    exc
                ),
            },
        )

        return {
            **state,
            "artifacts": artifacts,
            "test_results": (
                test_results
            ),
            "audit_log": audit_log,
            "status": "rollback",
        }

    retry_count = state.get(
        "retry_count",
        {},
    )

    testing_retries = (
        retry_count.get(
            "testing",
            0,
        )
    )

    passed = test_results.get(
        "passed",
        False,
    )

    audit_log = append_audit_event(
        audit_log,
        event="tests_executed",
        details={
            "passed": bool(
                passed
            ),
            "exit_code": (
                test_results.get(
                    "exit_code"
                )
            ),
            "retry": (
                testing_retries
            ),
            "duration_seconds": (
                test_results.get(
                    "duration_seconds"
                )
            ),
            "forced_failure": (
                test_results.get(
                    "forced_failure",
                    False,
                )
            ),
            "actual_test_passed": (
                test_results.get(
                    "actual_test_passed"
                )
            ),
        },
    )

    if passed:
        next_status = "testing"

    elif (
        testing_retries
        >= MAX_TEST_RETRIES
    ):
        next_status = "rollback"

    else:
        next_status = (
            "failure_analysis"
        )

    return {
        **state,
        "artifacts": artifacts,
        "test_results": (
            test_results
        ),
        "audit_log": audit_log,
        "status": next_status,
    }


def failure_analysis_node(
    state: SDLCState,
) -> SDLCState:
    retry_count = state.get(
        "retry_count",
        {},
    )

    testing_retries = (
        retry_count.get(
            "testing",
            0,
        )
    )

    audit_log = list(
        state.get(
            "audit_log",
            [],
        )
    )

    if (
        testing_retries
        >= MAX_TEST_RETRIES
    ):
        audit_log = append_audit_event(
            audit_log,
            event=(
                "repair_limit_reached"
            ),
            details={
                "testing_retries": (
                    testing_retries
                ),
            },
        )

        return {
            **state,
            "audit_log": audit_log,
            "status": "rollback",
        }

    audit_log = append_audit_event(
        audit_log,
        event=(
            "failure_analysis_started"
        ),
        details={
            "retry": testing_retries,
        },
    )

    try:
        analysis = analyze_test_failure(
            raw_requirement=state[
                "raw_requirement"
            ],
            architecture=state.get(
                "architecture",
                {},
            ),
            tasks=state.get(
                "tasks",
                [],
            ),
            test_results=state.get(
                "test_results",
                {},
            ),
        )

    except Exception as exc:
        artifacts = [
            *state.get(
                "artifacts",
                [],
            ),
            {
                "type": (
                    "failure_analysis_error"
                ),
                "error": str(
                    exc
                ),
            },
        ]

        audit_log = append_audit_event(
            audit_log,
            event=(
                "failure_analysis_error"
            ),
            details={
                "error": str(
                    exc
                )
            },
        )

        return {
            **state,
            "artifacts": artifacts,
            "audit_log": audit_log,
            "status": "rollback",
        }

    analysis_data = (
        analysis.model_dump()
    )

    planner_authorized_files = {
        normalize_relative_path(
            path
        )
        for task in state.get(
            "tasks",
            [],
        )
        for path in task.get(
            "target_files",
            [],
        )
    }

    requested_files = [
        normalize_relative_path(
            path
        )
        for path in analysis_data.get(
            "affected_files",
            [],
        )
    ]

    authorized_repair_files = [
        path
        for path in requested_files
        if path
        in planner_authorized_files
    ]

    analysis_data[
        "affected_files"
    ] = authorized_repair_files

    retry_recommended = bool(
        authorized_repair_files
    )

    analysis_data[
        "retry_recommended"
    ] = retry_recommended

    artifacts = [
        *state.get(
            "artifacts",
            [],
        ),
        {
            "type": (
                "failure_analysis"
            ),
            "summary": (
                analysis.summary
            ),
            "root_causes": (
                analysis.root_causes
            ),
            "affected_files": (
                authorized_repair_files
            ),
            "recommended_actions": (
                analysis.recommended_actions
            ),
            "retry_recommended": (
                retry_recommended
            ),
        },
    ]

    audit_log = append_audit_event(
        audit_log,
        event=(
            "failure_analysis_completed"
        ),
        details={
            "affected_files": (
                authorized_repair_files
            ),
            "repair_authorized": (
                retry_recommended
            ),
            "root_causes_count": len(
                analysis.root_causes
            ),
        },
    )

    return {
        **state,
        "failure_analysis": (
            analysis_data
        ),
        "artifacts": artifacts,
        "audit_log": audit_log,
        "status": (
            "repair"
            if retry_recommended
            else "rollback"
        ),
    }


def repair_node(
    state: SDLCState,
) -> SDLCState:
    failure_analysis = state.get(
        "failure_analysis",
        {},
    )

    allowed_files = [
        normalize_relative_path(
            path
        )
        for path in failure_analysis.get(
            "affected_files",
            [],
        )
    ]

    audit_log = list(
        state.get(
            "audit_log",
            [],
        )
    )

    if not allowed_files:
        audit_log = append_audit_event(
            audit_log,
            event="repair_blocked",
            details={
                "reason": (
                    "No Planner-authorized "
                    "repair files."
                ),
            },
        )

        return {
            **state,
            "audit_log": audit_log,
            "status": "rollback",
        }

    retry_count = dict(
        state.get(
            "retry_count",
            {},
        )
    )

    current_retry = (
        retry_count.get(
            "testing",
            0,
        )
    )

    if (
        current_retry
        >= MAX_TEST_RETRIES
    ):
        return {
            **state,
            "status": "rollback",
        }

    audit_log = append_audit_event(
        audit_log,
        event="repair_started",
        details={
            "retry": (
                current_retry + 1
            ),
            "affected_files": (
                allowed_files
            ),
        },
    )

    repair_snapshot = dict(
        state.get(
            "repair_snapshot",
            {},
        )
    )

    if not repair_snapshot:
        try:
            repair_snapshot = (
                create_file_snapshot(
                    workspace_path=state[
                        "workspace_path"
                    ],
                    relative_paths=(
                        allowed_files
                    ),
                )
            )

        except Exception as exc:
            artifacts = [
                *state.get(
                    "artifacts",
                    [],
                ),
                {
                    "type": (
                        "snapshot_error"
                    ),
                    "error": str(
                        exc
                    ),
                },
            ]

            audit_log = append_audit_event(
                audit_log,
                event=(
                    "repair_snapshot_failed"
                ),
                details={
                    "error": str(
                        exc
                    )
                },
            )

            return {
                **state,
                "artifacts": artifacts,
                "audit_log": audit_log,
                "status": "rollback",
            }

    try:
        result = repair_files(
            workspace_path=state[
                "workspace_path"
            ],
            raw_requirement=state[
                "raw_requirement"
            ],
            architecture=state.get(
                "architecture",
                {},
            ),
            failure_analysis=(
                failure_analysis
            ),
            test_results=state.get(
                "test_results",
                {},
            ),
            allowed_files=(
                allowed_files
            ),
        )

        repair_scope = {
            "id": (
                f"repair-"
                f"{current_retry + 1}"
            ),
            "target_files": (
                allowed_files
            ),
        }

        validate_task_changes(
            workspace_path=state[
                "workspace_path"
            ],
            task=repair_scope,
            changes=result.changes,
        )

        repair_artifacts = (
            apply_changes(
                workspace_path=state[
                    "workspace_path"
                ],
                changes=result.changes,
            )
        )

    except Exception as exc:
        artifacts = [
            *state.get(
                "artifacts",
                [],
            ),
            {
                "type": (
                    "repair_error"
                ),
                "retry": (
                    current_retry + 1
                ),
                "error": str(
                    exc
                ),
            },
        ]

        audit_log = append_audit_event(
            audit_log,
            event="repair_failed",
            details={
                "retry": (
                    current_retry + 1
                ),
                "error": str(
                    exc
                ),
            },
        )

        return {
            **state,
            "repair_snapshot": (
                repair_snapshot
            ),
            "artifacts": artifacts,
            "audit_log": audit_log,
            "status": "rollback",
        }

    retry_count[
        "testing"
    ] = (
        current_retry + 1
    )

    repair_history = [
        *state.get(
            "repair_history",
            [],
        ),
        {
            "retry": (
                current_retry + 1
            ),
            "affected_files": (
                allowed_files
            ),
            "summary": (
                result.summary
            ),
            "notes": (
                result.notes
            ),
        },
    ]

    artifacts = [
        *state.get(
            "artifacts",
            [],
        ),
        *repair_artifacts,
        {
            "type": (
                "repair_summary"
            ),
            "retry": (
                current_retry + 1
            ),
            "affected_files": (
                allowed_files
            ),
            "summary": (
                result.summary
            ),
            "notes": (
                result.notes
            ),
        },
    ]

    audit_log = append_audit_event(
        audit_log,
        event="repair_completed",
        details={
            "retry": (
                current_retry + 1
            ),
            "affected_files": (
                allowed_files
            ),
            "changes_count": len(
                result.changes
            ),
        },
    )

    return {
        **state,
        "retry_count": (
            retry_count
        ),
        "repair_snapshot": (
            repair_snapshot
        ),
        "repair_history": (
            repair_history
        ),
        "artifacts": artifacts,
        "audit_log": audit_log,
        "status": "testing",
    }


def validation_node(
    state: SDLCState,
) -> SDLCState:
    audit_log = list(
        state.get(
            "audit_log",
            [],
        )
    )

    if state.get(
        "failed_tasks"
    ):
        validation_results = {
            "status": (
                "not_executed"
            ),
            "passed": False,
            "reason": (
                "Validation skipped "
                "because implementation "
                "failed."
            ),
        }

        audit_log = append_audit_event(
            audit_log,
            event=(
                "validation_skipped"
            ),
            details={
                "reason": (
                    "implementation_failed"
                )
            },
        )

        metrics = build_workflow_metrics(
            tasks=state.get(
                "tasks",
                [],
            ),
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
            approvals=state.get(
                "approvals",
                {},
            ),
            test_results=state.get(
                "test_results",
                {},
            ),
            validation_results=(
                validation_results
            ),
        )

        summary_state = {
            **state,
            "validation_results": (
                validation_results
            ),
            "metrics": metrics,
        }

        engineering_summary = (
            build_engineering_summary(
                state=summary_state,
                final_status="failed",
            )
        )

        return {
            **state,
            "validation_results": (
                validation_results
            ),
            "metrics": metrics,
            "engineering_summary": (
                engineering_summary
            ),
            "audit_log": audit_log,
            "status": "failed",
        }

    test_results = state.get(
        "test_results",
        {},
    )

    if not test_results.get(
        "passed",
        False,
    ):
        validation_results = {
            "status": (
                "not_executed"
            ),
            "passed": False,
            "reason": (
                "Validation skipped "
                "because tests failed."
            ),
        }

        audit_log = append_audit_event(
            audit_log,
            event=(
                "validation_skipped"
            ),
            details={
                "reason": (
                    "tests_failed"
                )
            },
        )

        metrics = build_workflow_metrics(
            tasks=state.get(
                "tasks",
                [],
            ),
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
            approvals=state.get(
                "approvals",
                {},
            ),
            test_results=(
                test_results
            ),
            validation_results=(
                validation_results
            ),
        )

        summary_state = {
            **state,
            "validation_results": (
                validation_results
            ),
            "metrics": metrics,
        }

        engineering_summary = (
            build_engineering_summary(
                state=summary_state,
                final_status="failed",
            )
        )

        return {
            **state,
            "validation_results": (
                validation_results
            ),
            "metrics": metrics,
            "engineering_summary": (
                engineering_summary
            ),
            "audit_log": audit_log,
            "status": "failed",
        }

    validation_results = {
        "status": "passed",
        "passed": True,
        "reason": (
            "Implementation completed "
            "and the automated regression "
            "and requirement-specific "
            "tests passed."
        ),
    }

    audit_log = append_audit_event(
        audit_log,
        event=(
            "validation_completed"
        ),
        details={
            "passed": True,
        },
    )

    metrics = build_workflow_metrics(
        tasks=state.get(
            "tasks",
            [],
        ),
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
        approvals=state.get(
            "approvals",
            {},
        ),
        test_results=(
            test_results
        ),
        validation_results=(
            validation_results
        ),
    )

    summary_state = {
        **state,
        "validation_results": (
            validation_results
        ),
        "metrics": metrics,
    }

    engineering_summary = (
        build_engineering_summary(
            state=summary_state,
            final_status="completed",
        )
    )

    audit_log = append_audit_event(
        audit_log,
        event="workflow_completed",
        details={
            "status": "completed",
            "metrics": metrics,
        },
    )

    return {
        **state,
        "validation_results": (
            validation_results
        ),
        "metrics": metrics,
        "engineering_summary": (
            engineering_summary
        ),
        "audit_log": audit_log,
        "status": "completed",
    }


def route_after_testing(
    state: SDLCState,
) -> str:
    test_results = state.get(
        "test_results",
        {},
    )

    if test_results.get(
        "passed",
        False,
    ):
        return "validation"

    retry_count = state.get(
        "retry_count",
        {},
    )

    testing_retries = (
        retry_count.get(
            "testing",
            0,
        )
    )

    if (
        testing_retries
        >= MAX_TEST_RETRIES
    ):
        return "rollback"

    return "failure_analysis"


def route_after_failure_analysis(
    state: SDLCState,
) -> str:
    analysis = state.get(
        "failure_analysis",
        {},
    )

    retry_count = state.get(
        "retry_count",
        {},
    )

    testing_retries = (
        retry_count.get(
            "testing",
            0,
        )
    )

    if (
        testing_retries
        >= MAX_TEST_RETRIES
    ):
        return "rollback"

    if (
        analysis.get(
            "retry_recommended",
            False,
        )
        and analysis.get(
            "affected_files",
            [],
        )
    ):
        return "repair"

    return "rollback"


def rollback_node(
    state: SDLCState,
) -> SDLCState:
    snapshot = dict(
        state.get(
            "implementation_snapshot",
            {},
        )
    )

    created_files = list(
        state.get(
            "implementation_created_files",
            [],
        )
    )

    artifacts = list(
        state.get(
            "artifacts",
            [],
        )
    )

    audit_log = list(
        state.get(
            "audit_log",
            [],
        )
    )

    audit_log = append_audit_event(
        audit_log,
        event="rollback_started",
        details={
            "snapshot_files": len(
                snapshot
            ),
            "created_files": len(
                created_files
            ),
        },
    )

    if (
        not snapshot
        and not created_files
    ):
        artifacts.append(
            {
                "type": (
                    "rollback_not_required"
                ),
                "reason": (
                    "No implementation changes "
                    "were recorded, so there is "
                    "nothing to restore."
                ),
            }
        )

        audit_log = append_audit_event(
            audit_log,
            event=(
                "rollback_not_required"
            ),
            details={
                "reason": (
                    "No repository changes "
                    "were recorded."
                )
            },
        )

        metrics = build_workflow_metrics(
            tasks=state.get(
                "tasks",
                [],
            ),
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
            approvals=state.get(
                "approvals",
                {},
            ),
            test_results=state.get(
                "test_results",
                {},
            ),
        )

        summary_state = {
            **state,
            "artifacts": artifacts,
            "metrics": metrics,
        }

        engineering_summary = (
            build_engineering_summary(
                state=summary_state,
                final_status="failed",
            )
        )

        audit_log = append_audit_event(
            audit_log,
            event="workflow_failed",
            details={
                "reason": (
                    "workflow_stopped_before_write"
                ),
                "metrics": metrics,
            },
        )

        return {
            **state,
            "artifacts": artifacts,
            "audit_log": audit_log,
            "metrics": metrics,
            "engineering_summary": (
                engineering_summary
            ),
            "status": "failed",
        }

    try:
        if snapshot:
            rollback_artifacts = (
                restore_file_snapshot(
                    workspace_path=state[
                        "workspace_path"
                    ],
                    snapshot=snapshot,
                )
            )

            artifacts.extend(
                rollback_artifacts
            )

        workspace_root = Path(
            state[
                "workspace_path"
            ]
        ).resolve()

        deleted_created_files: list[
            str
        ] = []

        for relative_path in created_files:
            normalized_path = (
                normalize_relative_path(
                    relative_path
                )
            )

            target = (
                workspace_root
                / normalized_path
            ).resolve()

            if (
                target != workspace_root
                and workspace_root
                not in target.parents
            ):
                raise ValueError(
                    "Rollback target outside "
                    "workspace: "
                    f"{normalized_path}"
                )

            if target.exists():
                if not target.is_file():
                    raise ValueError(
                        "Rollback expected a "
                        "created file but found "
                        "a non-file path: "
                        f"{normalized_path}"
                    )

                target.unlink()

                deleted_created_files.append(
                    normalized_path
                )

                artifacts.append(
                    {
                        "type": (
                            "rollback_file"
                        ),
                        "path": (
                            normalized_path
                        ),
                        "action": (
                            "delete_created_file"
                        ),
                    }
                )

    except Exception as exc:
        artifacts.append(
            {
                "type": (
                    "rollback_error"
                ),
                "error": str(
                    exc
                ),
            }
        )

        audit_log = append_audit_event(
            audit_log,
            event="rollback_failed",
            details={
                "error": str(
                    exc
                )
            },
        )

        metrics = build_workflow_metrics(
            tasks=state.get(
                "tasks",
                [],
            ),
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
            approvals=state.get(
                "approvals",
                {},
            ),
            test_results=state.get(
                "test_results",
                {},
            ),
        )

        summary_state = {
            **state,
            "artifacts": artifacts,
            "metrics": metrics,
        }

        engineering_summary = (
            build_engineering_summary(
                state=summary_state,
                final_status="failed",
            )
        )

        return {
            **state,
            "artifacts": artifacts,
            "audit_log": audit_log,
            "metrics": metrics,
            "engineering_summary": (
                engineering_summary
            ),
            "status": "failed",
        }

    restored_files = list(
        snapshot.keys()
    )

    rollback_history = [
        *state.get(
            "rollback_history",
            [],
        ),
        {
            "reason": (
                "Automated implementation "
                "or repair did not produce "
                "a valid result."
            ),
            "restored_files": (
                restored_files
            ),
            "deleted_created_files": (
                deleted_created_files
            ),
            "retry_count": (
                state.get(
                    "retry_count",
                    {},
                ).get(
                    "testing",
                    0,
                )
            ),
        },
    ]

    artifacts.append(
        {
            "type": (
                "rollback_summary"
            ),
            "restored_files": (
                restored_files
            ),
            "deleted_created_files": (
                deleted_created_files
            ),
            "reason": (
                "Restored the repository "
                "to its pre-implementation "
                "state."
            ),
        }
    )

    audit_log = append_audit_event(
        audit_log,
        event="rollback_completed",
        details={
            "restored_files": (
                restored_files
            ),
            "deleted_created_files": (
                deleted_created_files
            ),
        },
    )

    metrics = build_workflow_metrics(
        tasks=state.get(
            "tasks",
            [],
        ),
        retry_count=state.get(
            "retry_count",
            {},
        ),
        repair_history=state.get(
            "repair_history",
            [],
        ),
        rollback_history=(
            rollback_history
        ),
        approvals=state.get(
            "approvals",
            {},
        ),
        test_results=state.get(
            "test_results",
            {},
        ),
    )

    summary_state = {
        **state,
        "rollback_history": (
            rollback_history
        ),
        "artifacts": artifacts,
        "metrics": metrics,
    }

    engineering_summary = (
        build_engineering_summary(
            state=summary_state,
            final_status="failed",
        )
    )

    audit_log = append_audit_event(
        audit_log,
        event="workflow_failed",
        details={
            "reason": "rollback",
            "metrics": metrics,
        },
    )

    return {
        **state,
        "rollback_history": (
            rollback_history
        ),
        "artifacts": artifacts,
        "metrics": metrics,
        "engineering_summary": (
            engineering_summary
        ),
        "audit_log": audit_log,
        "status": "failed",
    }

    