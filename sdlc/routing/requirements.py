from sdlc.state.models import SDLCState


def route_after_architecture(state: SDLCState) -> str:
    unresolved_questions = (
        state.get("architecture", {})
        .get("unresolved_questions", [])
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
        return "failed"

    return "testing"


def route_after_testing(
    state: SDLCState,
) -> str:
    test_results = state.get(
        "test_results",
        {}
    )

    if test_results.get(
        "passed",
        False,
    ):
        return "validation"

    return "failed"

