import argparse
from pprint import pprint
from uuid import uuid4

from dotenv import load_dotenv
from langgraph.types import Command

from sdlc.graph import build_sdlc_graph


load_dotenv(
    override=True
)


def handle_clarification(
    payload: dict,
) -> str:
    questions = payload.get(
        "questions",
        [],
    )

    print(
        "\n=== HUMAN INPUT REQUIRED ==="
    )

    if questions:
        print(
            "\nClarification questions:"
        )

        for index, question in enumerate(
            questions,
            start=1,
        ):
            print(
                f"{index}. {question}"
            )

    while True:
        print()

        human_response = input(
            "Enter clarification response: "
        ).strip()

        if human_response:
            return human_response

        print(
            "A clarification response is "
            "required to continue the workflow."
        )


def handle_approval(
    payload: dict,
) -> str:
    print(
        "\n=== HUMAN APPROVAL REQUIRED ==="
    )

    message = payload.get(
        "message"
    )

    if message:
        print(
            f"\n{message}"
        )

    tasks = payload.get(
        "tasks",
        [],
    )

    if tasks:
        print(
            "\nGoverned engineering tasks:"
        )

        for index, task in enumerate(
            tasks,
            start=1,
        ):
            print()

            print(
                f"{index}. "
                f"{task.get('id', 'unknown')}"
            )

            print(
                "   Title: "
                f"{task.get('title', '')}"
            )

            print(
                "   Risk: "
                f"{task.get('risk', '')}"
            )

            description = task.get(
                "description"
            )

            if description:
                print(
                    "   Description: "
                    f"{description}"
                )

            target_files = task.get(
                "target_files",
                [],
            )

            if target_files:
                print(
                    "   Target files:"
                )

                for path in target_files:
                    print(
                        f"   - {path}"
                    )

            governance_reasons = task.get(
                "governance_reasons",
                [],
            )

            if governance_reasons:
                print(
                    "   Governance reasons:"
                )

                for reason in governance_reasons:
                    print(
                        f"   - {reason}"
                    )

    print(
        "\nAllowed responses:"
    )

    print(
        "- approve"
    )

    print(
        "- reject"
    )

    while True:
        print()

        decision = input(
            "Approve governed changes? "
            "[approve/reject]: "
        ).strip().lower()

        if decision in {
            "approve",
            "reject",
        }:
            return decision

        print(
            "Invalid response. "
            "Enter 'approve' or 'reject'."
        )


def handle_interrupt(
    interruption,
) -> str:
    payload = interruption.value

    if not isinstance(
        payload,
        dict,
    ):
        raise ValueError(
            "Unsupported interrupt payload. "
            "Expected a dictionary."
        )

    interrupt_type = payload.get(
        "type"
    )

    if (
        interrupt_type
        == "clarification_required"
    ):
        return handle_clarification(
            payload
        )

    if (
        interrupt_type
        == "approval_required"
    ):
        return handle_approval(
            payload
        )

    raise ValueError(
        "Unsupported interrupt type: "
        f"{interrupt_type}"
    )


def print_workflow_summary(
    result: dict,
    run_id: str,
) -> None:
    print(
        "\n=== WORKFLOW FINISHED ==="
    )

    print(
        f"Run ID: {run_id}"
    )

    print(
        f"Status: "
        f"{result.get('status')}"
    )

    metrics = result.get(
        "metrics",
        {},
    )

    if metrics:
        print(
            "\n=== WORKFLOW METRICS ==="
        )

        pprint(
            metrics
        )

    engineering_summary = (
        result.get(
            "engineering_summary",
            {},
        )
    )

    if engineering_summary:
        print(
            "\n=== ENGINEERING SUMMARY ==="
        )

        pprint(
            engineering_summary
        )

    audit_log = result.get(
        "audit_log",
        [],
    )

    if audit_log:
        print(
            "\n=== AUDIT TRAIL ==="
        )

        for index, event in enumerate(
            audit_log,
            start=1,
        ):
            print(
                f"{index}. "
                f"{event.get('event', 'unknown')}"
            )

            timestamp = event.get(
                "timestamp"
            )

            if timestamp:
                print(
                    f"   Timestamp: {timestamp}"
                )

            details = event.get(
                "details",
                {},
            )

            if details:
                print(
                    "   Details:"
                )

                pprint(
                    details,
                    indent=6,
                )


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--workspace",
        default="./app",
        help=(
            "Path to the project the SDLC "
            "system will operate on"
        ),
    )

    parser.add_argument(
        "--requirement",
        default=(
            "Add expiration support "
            "to shortened URLs."
        ),
        help=(
            "Engineering requirement "
            "to process"
        ),
    )

    parser.add_argument(
        "--force-test-failure",
        action="store_true",
        help=(
            "Force automated testing to fail "
            "in order to demonstrate failure "
            "analysis, retries, repair, and "
            "rollback behavior."
        ),
    )

    args = parser.parse_args()

    graph = build_sdlc_graph()

    run_id = (
        f"run_{uuid4().hex[:8]}"
    )

    config = {
        "configurable": {
            "thread_id": run_id,
        }
    }

    initial_state = {
        "run_id": run_id,
        "workspace_path": (
            args.workspace
        ),
        "raw_requirement": (
            args.requirement
        ),
        "normalized_requirement": {},
        "ambiguities": [],
        "assumptions": [],
        "repository_context": {},
        "architecture": {},
        "clarification_questions": [],
        "clarification_response": "",
        "clarification_history": [],
        "tasks": [],
        "completed_tasks": [],
        "failed_tasks": [],
        "artifacts": [],
        "test_results": {},
        "failure_analysis": {},
        "validation_results": {},
        "risks": [],
        "retry_count": {},
        "approvals": {},
        "audit_log": [],
        "metrics": {},
        "engineering_summary": {},
        "repair_history": [],
        "rollback_history": [],
        "repair_snapshot": {},
        "implementation_snapshot": {},
        "implementation_created_files": [],

        #
        # Controlled Scenario 3 simulation.
        #
        # False during normal runs.
        # True only when explicitly requested
        # through --force-test-failure.
        #

        "force_test_failure": (
            args.force_test_failure
        ),

        "status": "created",
    }

    if args.force_test_failure:
        print(
            "\n=== CONTROLLED FAILURE MODE ==="
        )

        print(
            "Automated test failure injection "
            "is enabled for this run."
        )

        print(
            "Real pytest execution will still "
            "occur, but the workflow will treat "
            "the result as failed in order to "
            "exercise retry and rollback logic."
        )

    result = graph.invoke(
        initial_state,
        config=config,
    )

    print(
        "\n=== SDLC RESULT ==="
    )

    pprint(
        result
    )

    #
    # Human-in-the-loop execution.
    #
    # A single workflow can interrupt multiple
    # times, for example:
    #
    # architecture
    #     -> clarification
    #     -> architecture
    #     -> planner
    #     -> approval
    #
    # Every resume operation uses the same
    # LangGraph thread_id.
    #

    while "__interrupt__" in result:
        interruptions = result.get(
            "__interrupt__",
            [],
        )

        if not interruptions:
            break

        interruption = interruptions[
            0
        ]

        human_response = (
            handle_interrupt(
                interruption
            )
        )

        result = graph.invoke(
            Command(
                resume=human_response
            ),
            config=config,
        )

        print(
            "\n=== RESUMED SDLC RESULT ==="
        )

        pprint(
            result
        )

    print_workflow_summary(
        result=result,
        run_id=run_id,
    )


if __name__ == "__main__":
    main()