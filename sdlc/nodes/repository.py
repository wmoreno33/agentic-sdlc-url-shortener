from sdlc.agents.repository_analyzer import (
    analyze_repository,
)
from sdlc.core.audit import (
    append_audit_event,
)
from sdlc.state.models import (
    SDLCState,
)


def repository_analysis_node(
    state: SDLCState,
) -> SDLCState:
    workspace_path = state.get(
        "workspace_path",
        "",
    )

    if not workspace_path:
        raise ValueError(
            "workspace_path is required"
        )

    normalized_requirement = state.get(
        "normalized_requirement",
        {},
    )

    analysis = analyze_repository(
        workspace_path=workspace_path,
        normalized_requirement=(
            normalized_requirement
        ),
    )

    repository_context = (
        analysis.model_dump()
    )

    relevant_files = (
        repository_context.get(
            "relevant_files",
            [],
        )
    )

    affected_components = (
        repository_context.get(
            "affected_components",
            [],
        )
    )

    audit_log = append_audit_event(
        state.get(
            "audit_log",
            [],
        ),
        event="repository_analyzed",
        details={
            "relevant_files_count": len(
                relevant_files
            ),
            "affected_components_count": len(
                affected_components
            ),
            "risks_count": len(
                repository_context.get(
                    "risks",
                    [],
                )
            ),
        },
    )

    return {
        **state,
        "repository_context": (
            repository_context
        ),
        "audit_log": audit_log,
        "status": "architecture",
    }