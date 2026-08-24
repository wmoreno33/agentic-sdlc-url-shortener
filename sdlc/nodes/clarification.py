from langgraph.types import interrupt

from sdlc.core.audit import (
    append_audit_event,
)
from sdlc.state.models import (
    SDLCState,
)


def clarification_node(
    state: SDLCState,
) -> SDLCState:
    architecture = state.get(
        "architecture",
        {},
    )

    questions = list(
        architecture.get(
            "unresolved_questions",
            [],
        )
    )

    if not questions:
        return {
            **state,
            "clarification_questions": [],
            "status": "architecture",
        }

    audit_log = append_audit_event(
        state.get(
            "audit_log",
            [],
        ),
        event="clarification_requested",
        details={
            "questions_count": len(
                questions
            ),
            "questions": questions,
        },
    )

    human_response = interrupt(
        {
            "type": (
                "clarification_required"
            ),
            "questions": questions,
        }
    )

    clarification_response = str(
        human_response
    ).strip()

    clarification_history = [
        *state.get(
            "clarification_history",
            [],
        ),
        {
            "questions": questions,
            "response": (
                clarification_response
            ),
        },
    ]

    audit_log = append_audit_event(
        audit_log,
        event="clarification_received",
        details={
            "questions_count": len(
                questions
            ),
            "response_received": bool(
                clarification_response
            ),
        },
    )

    return {
        **state,
        "clarification_questions": (
            questions
        ),
        "clarification_response": (
            clarification_response
        ),
        "clarification_history": (
            clarification_history
        ),
        "audit_log": audit_log,
        "status": "architecture",
    }