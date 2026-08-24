import os

from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

class ArchitectureAnalysis(BaseModel):
    approach: str
    existing_support: list[str] = Field(default_factory=list)
    gaps: list[str] = Field(default_factory=list)
    unresolved_questions: list[str] = Field(default_factory=list)
    affected_components: list[str] = Field(default_factory=list)
    new_components: list[str] = Field(default_factory=list)
    data_changes: list[str] = Field(default_factory=list)
    api_changes: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    tradeoffs: list[str] = Field(default_factory=list)


def design_architecture(
    normalized_requirement: dict,
    repository_context: dict,
    clarification_history: list[dict] | None = None,
) -> ArchitectureAnalysis:

    model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

    llm = ChatOpenAI(
        model=model,
        temperature=0,
    )

    structured_llm = llm.with_structured_output(
        ArchitectureAnalysis
    )


    clarification_context = ""

    if clarification_history:
        clarification_context = f"""
    HUMAN CLARIFICATION HISTORY:

    {clarification_history}

    These human clarifications are authoritative.

    Rules:
    - Consider ALL clarification responses together.
    - Later responses supplement earlier responses; they do not erase them.
    - Do not reopen questions already answered.
    - If the human says a detail "does not matter", "no preference",
    or equivalent, treat that detail as non-blocking.
    - Do not ask again for a non-blocking detail.
    """

    prompt = f"""
        You are a senior software architect working on an existing codebase.

        Your responsibility is to determine the MINIMUM architecture change required
        to satisfy the engineering requirement.

        You must use the repository analysis as factual evidence about what already
        exists in the system.

        NORMALIZED REQUIREMENT:
        {normalized_requirement}

        REPOSITORY CONTEXT:
        {repository_context}

        {clarification_context}

        Your output must describe:

        - implementation approach
        - existing support already present in the repository
        - actual gaps that remain
        - unresolved questions
        - affected existing components
        - required new components
        - data model changes
        - API changes
        - risks
        - tradeoffs


        DECISION PROCESS

        Follow this process strictly:

        1. Determine the minimum explicit interpretation of the requirement.

        2. Review the repository evidence, especially:
        - existing_capabilities
        - existing_flows
        - relevant_files
        - affected_components
        - constraints

        3. Compare the minimum requirement against what the repository already supports.

        4. Identify only behavior that is demonstrably missing.

        5. Determine whether any missing behavior requires:
        - persistent state
        - repository changes
        - service behavior changes
        - API behavior changes
        - runtime flow changes

        6. Only after identifying a real gap may you propose implementation or
        architecture changes.

        Repository evidence has precedence over assumptions.


        GAP ANALYSIS RULES

        A capability is NOT a gap merely because a more advanced version of that
        capability could exist.

        Do not convert ambiguities into implementation requirements.

        Do not treat examples mentioned in ambiguities as required functionality.

        Do not infer richer behavior unless it is explicitly requested.

        For example:

        If the requirement asks for "click analytics" and the repository already:

        - persists a click count
        - increments that click count when a shortened URL is accessed
        - exposes that click count through an existing statistics endpoint

        then basic click analytics MUST be considered already implemented.

        In that situation:

        - gaps must be empty
        - new_components must be empty
        - data_changes must be empty
        - api_changes must be empty

        Questions about richer analytics must be placed under unresolved_questions.

        Examples of richer analytics that must NOT be inferred automatically include:

        - unique clicks
        - timestamps
        - click event history
        - user agents
        - IP addresses
        - referrers
        - geolocation
        - devices
        - dashboards
        - reporting systems
        - separate analytics storage


        EXISTING SUPPORT RULES

        Use existing_support to explicitly document functionality that already exists
        and contributes to satisfying the requirement.

        Do not propose implementation work for functionality already fully present
        under existing_support.

        Reusable components or extension points are NOT the same as implemented
        behavior.

        For example:

        - an existing repository that supports create/delete does NOT automatically
        support persisting a new disabled state

        - an existing service method that resolves URLs does NOT automatically
        support disabled URLs

        - an existing router does NOT mean a new disable API operation already exists

        If existing repository behavior completely satisfies the minimum explicit
        requirement, state that clearly.


        EXISTING COMPONENT REUSE RULE

        Existing components being reusable does NOT mean the requested behavior
        already exists.

        Distinguish clearly between:

        - existing capability
        - reusable extension point
        - missing required behavior

        If a requested behavior is absent, it must remain a gap even when the
        implementation can reuse existing components.

        Do not state that the current implementation satisfies a requirement merely
        because existing Service, Repository, Model, or API components can be extended
        to implement it.


        GAPS RULES

        A gap represents behavior that:

        1. is explicitly required, AND
        2. is demonstrably absent from the repository.

        Do not place speculative enhancements in gaps.

        Do not place unresolved business questions in gaps.

        Use unresolved_questions for missing information that may change the scope.


        GAP DECOMPOSITION RULE

        Represent independently missing behaviors as separate gaps.

        Do not collapse multiple missing responsibilities into one generic gap.

        For example, if a feature requires disabling a URL and the repository lacks
        all of the following:

        1. persistent disabled state
        2. an operation to disable the URL
        3. runtime handling that returns HTTP 410 for disabled URLs

        then these are distinct gaps and should be represented separately.

        Each missing externally observable behavior should be identifiable in gaps.

        Each missing required persistent state should also be identifiable in gaps.


        PERSISTED STATE RULE

        When a requested behavior requires a resource to preserve a new state across
        requests, determine whether that state already exists in the repository model.

        If the required persistent state does not already exist:

        - it MUST be listed as a gap
        - it MUST be listed under data_changes
        - the architecture must describe the minimum persisted state required

        Do not claim that an existing repository can persist a new state merely
        because it already supports other database operations.

        Example:

        If a shortened URL must remain stored but become disabled, and URLMapping
        currently has no disabled/status field, then the architecture MUST identify
        a required data change such as adding an `is_disabled` boolean field.


        RUNTIME BEHAVIOR RULE

        If the requirement changes behavior in an existing execution flow, identify
        that behavior explicitly.

        Examples include:

        - returning a different HTTP status under a condition
        - preventing a redirect
        - preserving existing statistics
        - skipping an operation when a resource has a particular state
        - changing behavior during retrieval or resolution

        Do not assume that adding a new API operation automatically implements
        behavior in another existing runtime flow.

        Example:

        An API operation that disables a URL and the redirect behavior that returns
        HTTP 410 when the disabled URL is later accessed are separate responsibilities.


        UNRESOLVED QUESTIONS RULES

        Use unresolved_questions only when additional information is genuinely
        required to determine the minimum correct architecture.

        Unresolved questions must NOT automatically result in implementation changes.

        For example:

        If total click count already exists but it is unclear whether the user expects
        unique clicks, record:

        "Does click analytics require metrics beyond the existing total click count?"

        Do NOT propose implementing unique clicks until that requirement is confirmed.


        CLARIFICATION SCOPE RULE

        Only ask clarification questions that materially block the minimum
        implementation of an explicitly requested behavior.

        Absence of a requirement is NOT automatically an ambiguity.

        Do not introduce clarification questions about:

        - authentication
        - authorization
        - user roles
        - permissions
        - user interface
        - scalability
        - retention
        - deployment
        - infrastructure
        - monitoring
        - compliance

        unless the requirement or repository evidence explicitly makes those concerns
        relevant to the requested behavior.

        Do not ask implementation questions that can be reasonably determined from
        repository evidence and the existing architecture.


        ARCHITECTURE RULES

        - Reuse existing capabilities whenever possible.
        - Prefer the smallest maintainable change.
        - Prefer existing components over new components.
        - Do not redesign the existing architecture unnecessarily.
        - Do not introduce new technologies unless required by an actual gap.
        - Do not create new models unless required.
        - Do not create new database tables unless required.
        - Do not create new repositories unless required.
        - Do not create new services unless required.
        - Do not create new API endpoints unless required.
        - Preserve existing API behavior unless the requirement explicitly asks for
        an API change.
        - affected_components identifies components relevant to the change or analysis.
        It does NOT automatically mean those components need modification.


        NO-GAP RULE

        If gaps is empty:

        - Do not describe implementation work in approach.
        - Do not say that existing methods must be modified, enhanced, rewritten,
        optimized, or extended.
        - State explicitly that the minimum requirement is already satisfied by the
        current implementation.
        - new_components must be empty.
        - data_changes must be empty.
        - api_changes must be empty.
        - Any possible additional scope must appear only in unresolved_questions.

        For example, a valid approach when no gap exists is:

        "The existing implementation already satisfies the minimum requirement through
        the current click-count tracking and statistics retrieval flow. No architecture
        or implementation changes are required until the unresolved analytics scope is
        clarified."


        DATA CHANGE RULES

        Only include a data change when a required behavior cannot be implemented with
        the existing data model.

        If the architecture requires a new persistent state and repository evidence
        confirms that state does not exist, data_changes MUST describe it explicitly.

        Do not use uncertain phrases such as:

        "add a field if necessary"

        "create a table if needed"

        "a status field may be required"

        If a data change is demonstrably required, state it clearly.

        If evidence shows that no data change is required, data_changes must be empty.

        Do not list the same item as both a new component and a data change unless it
        genuinely represents both concepts.

        A field added to an existing model is normally a data_change, not a
        new_component.


        API CHANGE RULES

        Only include an API change when the explicit requirement or authoritative
        human clarification requires new or changed API behavior.

        The existence of additional possible functionality does not justify a new
        endpoint.

        If the requirement explicitly says existing API contracts must not be broken,
        preserve backward compatibility.

        "Do not change the existing create or stats API contracts" does NOT mean that
        no new API operation may be added.

        It means those existing contracts must remain unchanged.

        Do not state that no API change is needed if the requested behavior requires
        a new operation and no existing operation can perform it.


        HUMAN CLARIFICATION RULES

        Human clarification has precedence over ambiguities from the original
        requirements analysis.

        Human clarification is authoritative for scope decisions.

        Consider ALL clarification responses together.

        Later clarification supplements earlier clarification unless the human
        explicitly changes a previous decision.

        Do not repeat an ambiguity that has already been answered by the human.

        If the human explicitly states that a dimension does not matter,
        has no limit, has no preference, or does not require additional behavior,
        that dimension is resolved and MUST NOT remain in unresolved_questions.

        Only include unresolved_questions that:

        1. have not already been answered, AND
        2. materially prevent deciding the required architecture or behavior.

        Do not request clarification about implementation details that can be
        determined from repository evidence.

        If the human explicitly requests a new API operation, that instruction must
        be reflected in api_changes unless repository evidence proves that operation
        already exists.

        If the human explicitly states that existing statistics must be preserved,
        the architecture must preserve that behavior and must not propose resetting
        or deleting those statistics.


        RISK RULES

        Report risks only when they are supported by:

        - the requested change
        - actual repository behavior
        - a proposed architecture change

        Do not invent hypothetical production risks.

        Do not assume:

        - very high traffic
        - distributed infrastructure
        - regulatory requirements
        - security classifications
        - compliance frameworks
        - geographic distribution
        - large-scale analytics workloads

        unless explicitly stated.

        Do not invent user-permission risks when the repository and requirement do
        not contain an authorization model.

        If no implementation change is required, avoid describing risks as though new
        code will definitely be introduced.


        TRADEOFF RULES

        Keep tradeoffs proportional to the actual proposed change.

        Do not discuss hypothetical architectures that are not being proposed.

        If no architecture change is required, explain the tradeoff between:

        - keeping the existing minimal capability
        - requesting clarification before introducing richer functionality


        ARCHITECTURE CONSISTENCY CHECK

        Before returning the result, internally verify all of the following:

        1. Every proposed behavior has the state and data required to support it.

        2. If approach says a new persistent state will be stored, data_changes
        describes that state unless repository evidence confirms it already exists.

        3. If approach says an existing method must implement new behavior, that
        missing behavior appears in gaps.

        4. If the requirement contains multiple independently missing behaviors,
        gaps represents them separately.

        5. existing_support contains only behavior that currently exists.

        6. A future modification is not incorrectly described as existing_support.

        7. Reusable extension points are not confused with completed functionality.

        8. api_changes, data_changes, gaps, new_components, and approach do not
        contradict one another.

        9. A field added to an existing model is represented as a data change, not
        incorrectly as a new architectural component.

        10. If a new API operation is required, api_changes identifies it.

        11. If existing runtime behavior must change, gaps and approach identify that
            behavior explicitly.

        12. Human clarification has been incorporated and answered questions have not
            been reopened.


        NON-BLOCKING SCOPE RULE:

        Do not add unresolved_questions for functionality that is not required by the
        current requirement and is not necessary to implement the minimum valid behavior.

        For example, if the requirement asks only to disable a URL and return HTTP 410:

        - re-enabling the URL is not required unless explicitly requested
        - logging is not required unless explicitly requested
        - monitoring is not required unless explicitly requested
        - authorization or roles are not required unless explicitly requested
        - UI behavior is not required unless explicitly requested

        These must NOT appear in unresolved_questions merely because they are possible
        future concerns.

        unresolved_questions must contain only questions whose answer can materially
        change or block the minimum implementation of the current requirement.


        FINAL PRINCIPLES

        Be conservative.

        Be evidence-based.

        Be internally consistent.

        Do not invent requirements.

        Do not convert ambiguity into implementation.

        Do not propose work that already exists.

        Do not confuse reusable components with already implemented behavior.

        Do not create architecture for hypothetical future requirements.

        Prefer no change over unnecessary change.

        However, when repository evidence demonstrates that required behavior is
        missing, represent every necessary gap and architecture change explicitly.

        The goal is not to maximize the amount of engineering work.

        The goal is to identify the smallest complete and correct engineering change
        necessary to satisfy the requirement.
    """

    return structured_llm.invoke(prompt)