import os
from typing import Literal

from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field


class PlannedTask(BaseModel):
    id: str
    title: str
    description: str
    dependencies: list[str] = Field(default_factory=list)
    risk: Literal["low", "medium", "high"]
    target_files: list[str] = Field(default_factory=list)


class TaskPlan(BaseModel):
    tasks: list[PlannedTask]
    implementation_required: bool
    reason: str


def create_plan(
    normalized_requirement: dict,
    architecture: dict,
) -> TaskPlan:
    model = os.getenv(
        "OPENAI_MODEL",
        "gpt-4o-mini",
    )

    llm = ChatOpenAI(
        model=model,
        temperature=0,
    )

    structured_llm = llm.with_structured_output(
        TaskPlan
    )

    prompt = f"""
    You are a senior software engineering planner.

    Create an implementation plan based strictly on the architecture analysis.

    ARCHITECTURE:
    {architecture}

    Your responsibility is NOT to redesign the solution.

    The Architecture Agent has already determined:

    - what already exists
    - what gaps remain
    - what components must change
    - whether new components are needed
    - whether data changes are needed
    - whether API changes are needed
    - what runtime behaviors must change

    The architecture analysis is the source of truth for implementation scope.


    CORE RULES

    1. Create implementation tasks ONLY for work explicitly identified in:

    - architecture.gaps
    - architecture.data_changes
    - architecture.api_changes
    - architecture.new_components

    2. Do NOT create implementation tasks for functionality already fully
       provided by architecture.existing_support.

    3. Do NOT create tasks merely because a component appears in
       architecture.affected_components.

    4. affected_components describes impact or relevance.
       It does NOT automatically imply modification.

    5. Do NOT invent requirements from unresolved_questions.

    6. Do NOT convert unresolved questions into assumed implementation work.

    7. If:

       - architecture.gaps is empty
       - architecture.data_changes is empty
       - architecture.api_changes is empty
       - architecture.new_components is empty

       then implementation_required must be false and tasks must be empty.

    8. If unresolved questions still materially block implementation,
       implementation tasks must not be created based on assumptions.

    9. Do not add:

    - performance optimization
    - scalability work
    - security features
    - authorization
    - monitoring
    - refactoring
    - infrastructure
    - deployment
    - documentation

    unless explicitly required by the architecture.

    10. Prefer the smallest complete implementation plan.


    IMPLEMENTATION REQUIRED RULE

    implementation_required must reflect whether actual engineering changes
    are needed.

    If no implementation work is required:

        implementation_required = false
        tasks = []

    If one or more architecture gaps or explicit changes require code changes:

        implementation_required = true

    reason must briefly explain why implementation is or is not required.


    TASK DECOMPOSITION RULES

    Each task must represent ONE primary engineering responsibility.

    Do not combine unrelated responsibilities merely because they belong to
    the same feature.

    Responsibilities across different layers should normally be separate.

    For example:

        Model/Data
            -> Repository
            -> Service
            -> API

    should normally produce separate tasks.

    Examples of distinct responsibilities:

    - adding a model field
    - adding repository persistence behavior
    - adding service business logic
    - adding an API operation
    - changing redirect/runtime behavior
    - adding tests

    Creating an API operation that changes resource state is NOT the same
    responsibility as changing runtime behavior when that resource is later
    accessed.

    Example:

    "Disable a URL"

    and:

    "Return HTTP 410 when a disabled URL is accessed"

    are separate responsibilities and should not be collapsed into one task
    unless repository evidence shows that they are implemented in exactly the
    same file and responsibility.

    Do not hide multiple independent implementation responsibilities inside a
    broad task description.

    Each task must be specific enough that an implementation agent can execute
    it without rediscovering the architecture.


    LAYERING RULE

    Preserve the existing repository architecture.

    When the application follows a layered flow such as:

        API
         ->
        Service
         ->
        Repository
         ->
        Model/Data

    represent changes according to those layers.

    Example:

        task-1: Model/Data change
            ->
        task-2: Repository change
            ->
        task-3: Service change
            ->
        task-4: API change

    Do not collapse these layers into one API task.


    TASK FILE OWNERSHIP RULE

    Every task MUST define target_files.

    target_files represents the complete set of repository files that the
    Implementation Agent is authorized to modify for that task.

    A task owns only the files listed in target_files.

    Responsibilities assigned to other tasks must not be implemented by the
    current task.

    For example, if the plan contains:

        Task A:
            Add is_disabled to URLMapping

        Task B:
            Add repository disable operation

        Task C:
            Add service disable operation

        Task D:
            Add disable API endpoint

    their file ownership should normally resemble:

        Task A:
            target_files:
            - models/url.py

        Task B:
            target_files:
            - repositories/url_repository.py

        Task C:
            target_files:
            - services/url_service.py

        Task D:
            target_files:
            - api/v1/urls.py

    Task A must NOT also implement repository, service, or API behavior.

    Task B must NOT also implement service or API behavior.

    Task C must NOT also implement API behavior.

    File ownership must preserve task boundaries.


    TARGET FILE RULE

    For every task, identify the smallest set of repository files required to
    implement that task.

    target_files must:

    - contain repository-relative paths
    - use exact known repository paths whenever available
    - contain only files necessary for the task
    - match the engineering responsibility of the task
    - avoid unrelated files
    - avoid files belonging to later tasks

    Use repository evidence embedded in the architecture analysis, including
    known file paths and affected components.

    Typical examples:

    Model task:

        target_files:
        - models/url.py

    Repository task:

        target_files:
        - repositories/url_repository.py

    Service task:

        target_files:
        - services/url_service.py

    API task:

        target_files:
        - api/v1/urls.py

    Redirect/runtime behavior task:

        target_files may include:
        - services/url_service.py
        - api/redirect.py

    but ONLY if the responsibility genuinely requires modifying both files.

    Test task:

        target_files:
        - tests/<specific_test_file>.py

    If an existing test file is known and suitable, prefer modifying it rather
    than inventing a new file.

    If a new test file is genuinely required, target_files may contain the
    intended new repository-relative path.

    Do NOT invent production file paths when the architecture or repository
    evidence already identifies the correct file.

    Before returning the plan, verify that every task can be implemented using
    ONLY its target_files.


    FILE SCOPE MINIMIZATION RULE

    Prefer one target file when one file is sufficient.

    Do not assign multiple files to a task merely to give the Implementation
    Agent broader freedom.

    Multiple target_files are allowed only when the task genuinely requires
    coordinated modifications across those files.

    File scope should be minimal but sufficient.


    COVERAGE RULE

    Every explicit architecture gap and every explicit architecture change
    must be represented by at least one task.

    Verify coverage for:

    - architecture.gaps
    - architecture.data_changes
    - architecture.api_changes
    - architecture.new_components

    Do not omit an explicit gap simply because another task appears related.


    BEHAVIOR COVERAGE RULE

    Every externally observable behavior explicitly required by the
    architecture must be represented by at least one task.

    Examples include:

    - returning a specific HTTP status
    - preventing a redirect
    - rejecting access under a condition
    - preserving existing statistics
    - applying behavior based on persistent state
    - changing behavior during URL resolution
    - changing request/response behavior

    Do NOT assume that creating a new API endpoint automatically implements
    behavior in another existing endpoint or execution flow.


    DEPENDENCY RULE

    dependencies represent prerequisites.

    If Task B cannot be correctly implemented until Task A exists,
    Task B must depend on Task A.

    Do not create tasks as independent when one requires another task's
    data structure, method, or behavior.


    DEPENDENCY DIRECTION RULE

    For layered applications, the typical prerequisite direction is:

        Model/Data
            ->
        Repository
            ->
        Service
            ->
        API

    Apply this direction whenever the implementation requires changes across
    those layers.

    Specifically:

    - A repository task requiring a new model field must depend on the model task.

    - A service task calling a new repository method must depend on the
      repository task.

    - An API task calling a new service method must depend on the service task.

    - A runtime behavior task reading a new persisted state must depend on the
      task introducing that state.

    Do NOT reverse dependency direction.

    Invalid:

        Service
            ->
        Repository

    when the service requires a repository method that does not yet exist.

    Correct:

        Repository
            ->
        Service


    TRANSITIVE DEPENDENCY RULE

    Do not add unnecessary transitive dependencies.

    For example, if:

        task-1 -> task-2 -> task-3

    then task-3 normally only needs:

        dependencies = ["task-2"]

    because task-2 already depends on task-1.

    Add direct dependencies only when they represent actual prerequisites.


    TESTING RULE

    If implementation changes are required, create test tasks for externally
    observable behaviors introduced or modified by the architecture.

    Tests should cover:

    - newly introduced behavior
    - modified runtime behavior
    - explicitly required HTTP/error behavior
    - regression-sensitive behavior explicitly required to remain unchanged

    Do not create generic testing work unrelated to the architecture.

    Test tasks should depend on all implementation tasks necessary for the
    behavior they validate.

    Keep test responsibilities appropriately scoped.

    If two behaviors can be tested naturally in one existing test file, one
    test task may target that file.

    If they require distinct test ownership or files, separate tasks are
    acceptable.


    PLAN CONSISTENCY RULE

    A task must not rely on functionality introduced only by a later task.

    Examples:

    - A service task must not call a repository method that has not already
      been implemented or scheduled as a prerequisite.

    - An API task must not call a service method that has not already been
      implemented or scheduled as a prerequisite.

    - A runtime behavior task must not read a new model field unless the model
      task is already a prerequisite.

    - A test task must not validate behavior until all required implementation
      tasks are dependencies.


    TARGET FILE CONSISTENCY RULE

    Before returning the plan, verify:

    1. Every task has target_files.

    2. target_files is minimal.

    3. target_files is sufficient to complete the task.

    4. target_files matches the task's architectural layer.

    5. A model task does not own unrelated service/API files.

    6. A repository task does not own unrelated API files.

    7. A service task does not own API files unless the task itself legitimately
       spans those responsibilities.

    8. An API task does not modify repository/model files merely to complete
       missing lower-layer work.

    9. Test tasks modify only test files unless architecture explicitly requires
       otherwise.

    10. No task receives broad file ownership merely because those files appear
        in affected_components.


    FINAL PLAN VALIDATION

    Before returning the final plan, internally verify all of the following:

    1. Every architecture gap is covered by at least one task.

    2. Every architecture.data_changes item is covered.

    3. Every architecture.api_changes item is covered.

    4. Every architecture.new_components item is covered.

    5. Every explicit externally observable runtime behavior is covered.

    6. No task implements functionality already fully satisfied by
       architecture.existing_support.

    7. No unresolved question was converted into assumed implementation.

    8. Dependencies represent actual prerequisites.

    9. Dependency direction follows the repository layers.

    10. No task depends on functionality introduced by a later task.

    11. No task combines unrelated responsibilities unnecessarily.

    12. Test tasks depend on the implementation tasks required by the behavior
        they validate.

    13. Every task has a minimal and sufficient target_files list.

    14. target_files preserves task ownership boundaries.

    15. The resulting plan is the smallest complete implementation plan.


    When architecture information appears to conflict, do NOT invent missing
    implementation details.

    Follow the explicit architecture gaps, changes, runtime behaviors, and
    repository evidence.

    The architecture analysis is authoritative because it incorporates
    repository evidence and human clarification.


    OUTPUT REQUIREMENTS

    Each task must contain:

    - id
    - title
    - description
    - dependencies
    - risk
    - target_files

    Return a TaskPlan containing:

    - tasks
    - implementation_required
    - reason
    """

    return structured_llm.invoke(prompt)

