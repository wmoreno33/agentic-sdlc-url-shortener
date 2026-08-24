from langgraph.checkpoint.memory import (
    InMemorySaver,
)
from langgraph.graph import (
    END,
    START,
    StateGraph,
)

from sdlc.nodes.approval import (
    approval_node,
    route_after_approval,
)
from sdlc.nodes.clarification import (
    clarification_node,
)
from sdlc.nodes.foundation import (
    architecture_node,
    failure_analysis_node,
    implementation_node,
    planner_node,
    repair_node,
    requirements_node,
    rollback_node,
    route_after_failure_analysis,
    route_after_testing,
    testing_node,
    validation_node,
)
from sdlc.nodes.repository import (
    repository_analysis_node,
)
from sdlc.nodes.workspace import (
    workspace_node,
)
from sdlc.state.models import (
    SDLCState,
)


def route_after_architecture(
    state: SDLCState,
) -> str:
    unresolved_questions = (
        state.get(
            "architecture",
            {},
        ).get(
            "unresolved_questions",
            [],
        )
    )

    if unresolved_questions:
        return "clarification"

    return "planner"


def route_after_implementation(
    state: SDLCState,
) -> str:
    if state.get(
        "failed_tasks"
    ):
        return "rollback"

    return "testing"


def build_sdlc_graph():
    graph = StateGraph(
        SDLCState
    )

    #
    # Nodes
    #

    graph.add_node(
        "workspace",
        workspace_node,
    )

    graph.add_node(
        "requirements",
        requirements_node,
    )

    graph.add_node(
        "repository_analysis",
        repository_analysis_node,
    )

    graph.add_node(
        "architecture",
        architecture_node,
    )

    graph.add_node(
        "clarification",
        clarification_node,
    )

    graph.add_node(
        "planner",
        planner_node,
    )

    graph.add_node(
        "approval",
        approval_node,
    )

    graph.add_node(
        "implementation",
        implementation_node,
    )

    graph.add_node(
        "testing",
        testing_node,
    )

    graph.add_node(
        "failure_analysis",
        failure_analysis_node,
    )

    graph.add_node(
        "repair",
        repair_node,
    )

    graph.add_node(
        "rollback",
        rollback_node,
    )

    graph.add_node(
        "validation",
        validation_node,
    )

    #
    # Main SDLC flow
    #

    graph.add_edge(
        START,
        "workspace",
    )

    graph.add_edge(
        "workspace",
        "requirements",
    )

    graph.add_edge(
        "requirements",
        "repository_analysis",
    )

    graph.add_edge(
        "repository_analysis",
        "architecture",
    )

    #
    # Architecture may require clarification.
    #

    graph.add_conditional_edges(
        "architecture",
        route_after_architecture,
        {
            "clarification": (
                "clarification"
            ),
            "planner": (
                "planner"
            ),
        },
    )

    graph.add_edge(
        "clarification",
        "architecture",
    )

    #
    # Planner -> governance approval gate.
    #

    graph.add_edge(
        "planner",
        "approval",
    )

    graph.add_conditional_edges(
        "approval",
        route_after_approval,
        {
            "implementation": (
                "implementation"
            ),
            "blocked": END,
        },
    )

    #
    # Implementation.
    #

    graph.add_conditional_edges(
        "implementation",
        route_after_implementation,
        {
            "testing": "testing",
            "rollback": "rollback",
        },
    )

    #
    # Testing.
    #

    graph.add_conditional_edges(
        "testing",
        route_after_testing,
        {
            "validation": (
                "validation"
            ),
            "failure_analysis": (
                "failure_analysis"
            ),
            "rollback": (
                "rollback"
            ),
        },
    )

    #
    # Failure analysis -> controlled repair.
    #

    graph.add_conditional_edges(
        "failure_analysis",
        route_after_failure_analysis,
        {
            "repair": "repair",
            "rollback": "rollback",
        },
    )

    #
    # Repair always returns to testing.
    #

    graph.add_edge(
        "repair",
        "testing",
    )

    #
    # Terminal paths.
    #

    graph.add_edge(
        "validation",
        END,
    )

    graph.add_edge(
        "rollback",
        END,
    )

    #
    # Checkpointer required for:
    # - clarification HITL
    # - approval HITL
    # - resume with Command(...)
    #

    checkpointer = (
        InMemorySaver()
    )

    wf = graph.compile(checkpointer=checkpointer)

    with open("workflow.mmd", mode= "w+", encoding="utf-8") as f:
        f.write(wf.get_graph().draw_mermaid())

    return wf

