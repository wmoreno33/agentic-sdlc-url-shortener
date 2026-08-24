from pathlib import Path

import pytest

from sdlc.agents.architecture_agent import (
    ArchitectureAnalysis,
)
from sdlc.agents.planner_agent import (
    TaskPlan,
)
from sdlc.agents.repository_analyzer import (
    RepositoryAnalysis,
)
from sdlc.agents.requirements_agent import (
    RequirementsAnalysis,
)
from sdlc.agents.testing_agent import (
    GeneratedTest,
)
from sdlc.graph import build_sdlc_graph


def test_foundation_graph_reaches_completed_state(
    monkeypatch,
):
    # ---------------------------------------------
    # REQUIREMENTS AGENT
    # ---------------------------------------------

    monkeypatch.setattr(
        "sdlc.nodes.foundation.analyze_requirements",
        lambda requirement: RequirementsAnalysis(
            summary=(
                "Create a URL shortener."
            ),
            functional_requirements=[
                "Create shortened URLs.",
            ],
            non_functional_requirements=[],
            ambiguities=[],
            assumptions=[],
            risk_level="low",
            needs_clarification=False,
        ),
    )

    # ---------------------------------------------
    # REPOSITORY ANALYZER
    # ---------------------------------------------

    monkeypatch.setattr(
        "sdlc.nodes.repository.analyze_repository",
        lambda **kwargs: RepositoryAnalysis(
            summary=(
                "The repository already contains "
                "a functional URL shortener."
            ),
            architecture=(
                "Layered FastAPI application."
            ),
            relevant_files=[],
            affected_components=[],
            existing_capabilities=[
                "Create shortened URLs.",
            ],
            existing_flows=[],
            constraints=[],
            risks=[],
        ),
    )

    # ---------------------------------------------
    # ARCHITECTURE AGENT
    # ---------------------------------------------

    monkeypatch.setattr(
        "sdlc.nodes.foundation.design_architecture",
        lambda **kwargs: ArchitectureAnalysis(
            approach=(
                "No implementation changes "
                "are required because the "
                "requested capability "
                "already exists."
            ),
            existing_support=[
                "The application already "
                "creates shortened URLs."
            ],
            gaps=[],
            unresolved_questions=[],
            affected_components=[],
            new_components=[],
            data_changes=[],
            api_changes=[],
            risks=[],
            tradeoffs=[],
        ),
    )

    # ---------------------------------------------
    # PLANNER
    # ---------------------------------------------

    monkeypatch.setattr(
        "sdlc.nodes.foundation.create_plan",
        lambda **kwargs: TaskPlan(
            tasks=[],
            implementation_required=False,
            reason=(
                "The requested capability "
                "already exists."
            ),
        ),
    )

    # ---------------------------------------------
    # TESTING AGENT
    # ---------------------------------------------

    monkeypatch.setattr(
        (
            "sdlc.nodes.foundation."
            "generate_requirement_test"
        ),
        lambda **kwargs: GeneratedTest(
            content=(
                "def "
                "test_generated_requirement():\n"
                "    assert True\n"
            ),
            summary=(
                "Generated requirement test."
            ),
        ),
    )

    # ---------------------------------------------
    # GENERATED TEST WRITER
    # ---------------------------------------------

    monkeypatch.setattr(
        (
            "sdlc.nodes.foundation."
            "write_generated_test"
        ),
        lambda **kwargs: Path(
            "generated_test.py"
        ),
    )

    # ---------------------------------------------
    # PYTEST EXECUTOR
    # ---------------------------------------------

    monkeypatch.setattr(
        "sdlc.nodes.foundation.run_pytest",
        lambda workspace_path,
        additional_test_paths=None: {
            "status": "passed",
            "passed": True,
            "exit_code": 0,
            "command": [
                "python",
                "-m",
                "pytest",
            ],
            "tests_path": "tests",
            "additional_test_paths": (
                additional_test_paths
                or []
            ),
            "duration_seconds": 0.01,
            "stdout": (
                "tests passed"
            ),
            "stderr": "",
            "timeout_seconds": 120,
        },
    )

    # ---------------------------------------------
    # GRAPH
    # ---------------------------------------------

    graph = build_sdlc_graph()

    workspace = Path(
        "app"
    )

    result = graph.invoke(
        {
            "run_id": "run_test",
            "workspace_path": str(
                workspace
            ),
            "raw_requirement": (
                "Create a URL shortener."
            ),
            "ambiguities": [],
            "assumptions": [],
            "repository_context": {},
            "completed_tasks": [],
            "failed_tasks": [],
            "artifacts": [],
            "risks": [],
            "retry_count": {},
            "approvals": {},
            "audit_log": [],
            "status": "created",
        },
        config={
            "configurable": {
                "thread_id": (
                    "test_foundation_graph"
                ),
            }
        },
    )

    assert (
        result["status"]
        == "completed"
    )

    assert (
        result["failed_tasks"]
        == []
    )

    assert (
        result[
            "normalized_requirement"
        ][
            "needs_clarification"
        ]
        is False
    )

    assert (
        result[
            "test_results"
        ][
            "passed"
        ]
        is True
    )

    assert (
        result[
            "validation_results"
        ][
            "passed"
        ]
        is True
    )

    generated_artifacts = [
        artifact
        for artifact in result[
            "artifacts"
        ]
        if artifact.get(
            "type"
        )
        == "generated_test"
    ]

    assert len(
        generated_artifacts
    ) == 1


def test_graph_rejects_invalid_workspace():
    graph = build_sdlc_graph()

    with pytest.raises(
        ValueError,
        match=(
            "Workspace does not exist"
        ),
    ):
        graph.invoke(
            {
                "run_id": (
                    "run_invalid_workspace"
                ),
                "workspace_path": (
                    "./does-not-exist"
                ),
                "raw_requirement": (
                    "Create a URL shortener."
                ),
                "ambiguities": [],
                "assumptions": [],
                "repository_context": {},
                "completed_tasks": [],
                "failed_tasks": [],
                "artifacts": [],
                "risks": [],
                "retry_count": {},
                "approvals": {},
                "audit_log": [],
                "status": "created",
            },
            config={
                "configurable": {
                    "thread_id": (
                        "test_invalid_workspace"
                    ),
                }
            },
        )

