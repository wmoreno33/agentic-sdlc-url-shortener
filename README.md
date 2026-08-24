# Agentic SDLC URL Shortener

An interview prototype demonstrating a controlled, stateful, agentic Software Development Life Cycle implemented with LangGraph.

The system accepts an engineering requirement, analyzes an existing repository, designs the required architecture changes, creates an implementation plan, applies governed code modifications, executes tests, performs bounded self-repair, and rolls back unsafe or unsuccessful changes when necessary.

The project intentionally combines LLM-driven reasoning with deterministic execution controls.

## Overview

The goal of this project is to demonstrate how an agentic system can participate in a realistic software development lifecycle without granting unrestricted autonomy to the LLM.

The workflow supports:

- Greenfield and brownfield engineering requirements
- Ambiguous requirements and human clarification
- Repository analysis and architecture design
- Dependency-aware task planning
- Human approval for governed changes
- Controlled file modifications
- Automated regression and requirement-specific testing
- Failure analysis and bounded self-repair
- Transactional rollback
- Validation, audit trails, metrics, and engineering summaries

The sample application is a FastAPI URL shortener, but the SDLC orchestration layer is designed to remain independent from URL-shortener-specific implementation details.

## Repository Architecture

```text
agentic-sdlc-url-shortener/
|
|-- app/                  # Brownfield application operated on by the workflow
|-- sdlc/                 # Reusable LangGraph-based SDLC orchestration layer
|-- tests/
|   |-- unit/
|   `-- integration/
|-- main.py
|-- pyproject.toml
|-- README.md
`-- workflow.mmd
```

The `app/` directory is the engineering workspace. The `sdlc/` directory contains the reusable orchestration system. This separation allows the workflow to operate on other repositories without embedding URL-shortener-specific behavior in the graph.

## Agentic SDLC Workflow

```text
START
  |
  v
Workspace Validation
  |
  v
Requirements Analysis
  |
  v
Repository Analysis
  |
  v
Architecture <-------------+
  |                         |
  +-- unresolved issues --> Clarification (human)
  |
  v
Planning
  |
  v
Governance
  |
  +-- approval required --> Human Approval -- reject --> BLOCKED
  |                              |
  |                           approve
  |                              |
  +------------------------------+
  |
  v
Implementation -- write failure ----------------------+
  |                                                    |
  v                                                    v
Testing -- pass --> Validation --> COMPLETED        Rollback
  |
  +-- fail --> Failure Analysis
                  |
                  +-- safe repair and retries remain --> Repair --+
                  |                                               |
                  +-- unsafe or retry limit reached --> Rollback  |
                                                                  |
                  +---------------------- back to Testing <-------+
```

The workflow is intentionally nonlinear. It contains conditional routing, retry loops, human interrupts, resumability, safe terminal states, recovery paths, and transactional rollback.

## Core Principle: Controlled Autonomy

The LLM does not directly control the development environment without restrictions. Responsibilities are divided between semantic reasoning and deterministic enforcement.

### LLM responsibilities

- Understand and normalize requirements
- Identify ambiguities and assumptions
- Analyze repository structure
- Design architecture changes
- Create engineering tasks
- Propose implementation changes
- Generate requirement-specific tests
- Analyze failures and propose repairs

### Deterministic Python responsibilities

- Enforce workspace and filesystem boundaries
- Validate allowed target files and protected paths
- Execute tests and determine pass/fail results
- Apply governance rules and human approval decisions
- Enforce retry limits and repair scope
- Create snapshots and perform rollback
- Produce audit events, metrics, and engineering summaries

The governing principle is:

```text
LLM proposes.
Deterministic policy decides.
```

## State Management

The workflow uses a typed `SDLCState` to preserve context across nodes, retries, human interrupts, and recovery paths.

Important fields include:

```python
run_id
workspace_path

raw_requirement
normalized_requirement
ambiguities
assumptions

repository_context
architecture

clarification_questions
clarification_response
clarification_history

tasks
completed_tasks
failed_tasks
artifacts

test_results
failure_analysis
validation_results
retry_count

approvals
risks

repair_snapshot
repair_history
implementation_snapshot
implementation_created_files
rollback_history

audit_log
metrics
engineering_summary
status
```

## Agent Responsibilities

### Requirements Agent

Converts the raw request into a normalized representation containing functional requirements, non-functional requirements, ambiguities, assumptions, risk, and clarification needs. The workflow does not silently invent missing decisions; it can pause for human clarification.

### Repository Analyzer

Inspects the existing application and identifies its architecture, relevant files, existing capabilities, affected components, constraints, flows, and risks. Architecture and planning therefore use the real brownfield repository rather than only the prompt.

### Architecture Agent

Combines requirements, repository context, and clarification history to determine implementation gaps, affected and new components, data and API changes, risks, tradeoffs, and unresolved questions. Unresolved questions route the graph to clarification and then back to architecture reevaluation.

### Planning Agent

Converts architecture gaps into dependency-aware engineering tasks. A task includes an ID, title, description, dependencies, risk, target files, and status. These target files establish the maximum downstream write scope.

```python
{
    "id": "task-1",
    "title": "Add the internal note field",
    "description": "Add nullable internal-note support without changing existing API behavior.",
    "dependencies": [],
    "risk": "medium",
    "target_files": ["models/url.py"],
    "status": "pending",
}
```

### Implementation Agent

Receives the workspace, task, architecture, and repository context and returns structured file changes. The changes are validated before they are applied:

```text
Implementation Agent
        |
        v
validate_task_changes()
        |
        v
apply_changes()
```

### Testing Agent

Runs the existing regression suite and generates a requirement-specific test under:

```text
tests/integration/.sdlc_generated/<run_id>/
```

Python executes pytest and determines success or failure. The LLM never declares that tests passed.

### Failure Analysis and Repair Agents

Failure analysis uses the requirement, architecture, plan, and test output to identify root causes and affected files. Proposed files are filtered against the Planner-authorized scope. Repair is permitted only when it is safe, authorized, and within the retry budget.

## Governance and Human-in-the-Loop

Deterministic policies evaluate every planned task. Approval may be required for high-risk work, database models, migrations, authentication or security areas, and sensitive configuration.

Two human-in-the-loop paths are supported:

1. **Clarification:** architecture pauses, asks questions, records the response, and reevaluates the design.
2. **Approval:** governed tasks pause before implementation. Approval continues the workflow; rejection ends safely as `blocked` before any files change.

Human approval does not bypass technical safeguards. Governance answers, “Is human authorization required?” Write policy independently answers, “Is this modification technically allowed?” Both must succeed.

## Write Policy

The write policy validates:

- Repository-relative paths
- Workspace containment
- Planner-authorized files
- Concrete file targets
- Create/update semantics
- Protected directories
- Secret and environment files

Examples of prohibited targets include:

```text
.env
.env.*
.git/
.venv/
__pycache__/
secrets/
*.pem
*.key
```

Neither implementation nor repair can expand its own permissions.

## Transactional Snapshots and Rollback

Before implementation begins, the system snapshots every existing file that may be modified and records every new file created during the transaction.

If implementation fails, repair becomes unsafe, or retries are exhausted, rollback:

- Restores modified files from `implementation_snapshot`
- Deletes files listed in `implementation_created_files`
- Records restored and deleted files, retry count, and reason

A workflow may finish with `status = failed` while leaving the repository itself healthy.

## Bounded Self-Repair

Repair is intentionally limited:

```python
MAX_TEST_RETRIES = 2
```

```text
Testing fails
    |
    v
Failure Analysis
    |
    v
Repair
    |
    +--------> Testing
```

After the retry limit, the graph rolls back instead of entering an unlimited autonomous modification loop. If the diagnosed file is outside the plan, the system also prefers rollback over unauthorized repair.

## Validation

Validation succeeds only after testing succeeds:

```text
Implementation -> Testing -> Validation -> COMPLETED
```

If tests never succeed, validation is never marked successful.

## Observability

The workflow maintains a structured audit trail. Representative events include:

```text
workflow_started
workspace_validated
requirement_analyzed
repository_analyzed
architecture_created
clarification_requested
clarification_received
plan_created
governance_evaluated
human_approval_requested
human_approval_decision
implementation_snapshot_created
implementation_task_started
implementation_task_completed
tests_executed
failure_analysis_completed
repair_completed
rollback_completed
validation_completed
workflow_completed
workflow_blocked
workflow_failed
```

Each event contains an event name, timestamp, and structured details. Terminal workflows also expose deterministic metrics and an engineering summary derived from actual state rather than an LLM-written narrative.

Example metrics:

```python
{
    "tasks_total": 3,
    "tasks_completed": 3,
    "tasks_failed": 0,
    "high_risk_tasks": 0,
    "human_approvals": 1,
    "test_retries": 2,
    "repairs": 2,
    "rollbacks": 1,
    "tests_passed": False,
    "validation_passed": False,
}
```

## Demonstrated Scenarios

### Scenario 1 — Clarification, Approval, Self-Repair, and Completion

```text
requirement
-> repository analysis
-> architecture
-> clarification
-> architecture reevaluation
-> planning
-> governance
-> human approval
-> implementation
-> tests fail
-> failure analysis
-> repair
-> tests pass
-> validation
-> completed
```

This scenario demonstrates the complete success path, including an ambiguous brownfield requirement, two human decisions, and bounded recovery from an implementation defect.

Final state: `completed`.

### Scenario 2 — Human Rejection and Safe Stop

The requirement modifies a sensitive database model and includes a migration. Governance requests approval, the human selects `reject`, and the workflow terminates before implementation.

```text
Status: blocked
files_changed_count: 0
repairs: 0
rollbacks: 0
```

This demonstrates that a governance rejection is a valid, safe terminal outcome—not a workflow crash.

### Scenario 3 — Retries Exhausted and Repository Restored

```text
implementation
-> testing failed
-> failure analysis
-> repair #1
-> testing failed
-> failure analysis
-> repair #2
-> testing failed
-> rollback
-> failed
```

The implementation produced an incompatible change outside the authorized repair scope. Testing detected the real regression, repair could not safely expand its permissions, retries were exhausted, and rollback restored all transaction files. The baseline suite passed again afterward.

Final state: `failed`, with `rollback.performed = True` and a healthy repository.

## Prerequisites

- Python 3.11 or later
- [uv](https://docs.astral.sh/uv/)
- An OpenAI API key

## Installation

Clone the repository and enter the project directory, then install dependencies:

```powershell
uv sync
```

Create a local `.env` file from the example and add your API key:

```powershell
Copy-Item .env.example .env
```

```dotenv
OPENAI_API_KEY=your_api_key_here
```

Never commit `.env` or real credentials.

## Run the Test Suite

```powershell
uv run python -m pytest tests -q
```

Expected baseline:

```text
......... [100%]
```

## Run the Workflow

Basic example:

```powershell
uv run python -m sdlc.demo `
  --workspace ./app `
  --requirement "Add expiration support to shortened URLs."
```

The same LangGraph thread ID is retained when clarification or approval interrupts are resumed.

### Scenario 1

```powershell
uv run python -m sdlc.demo `
  --workspace ./app `
  --requirement "Add an optional internal note field to shortened URLs without changing existing API behavior."
```

Respond to clarification with explicit storage, length, compatibility, and API-behavior constraints. Approve the governed model change when prompted.

### Scenario 2

```powershell
uv run python -m sdlc.demo `
  --workspace ./app `
  --requirement "Add an audit metadata field to the URLMapping database model while preserving all existing API contracts."
```

Select `reject` at the approval prompt and verify that the workflow ends as `blocked` with no implementation changes.

### Scenario 3

```powershell
uv run python -m sdlc.demo `
  --workspace ./app `
  --requirement "Add an optional internal note field to shortened URLs without changing existing API behavior." `
  --force-test-failure
```

Approve the governed change. The explicit flag belongs to the workflow state and is intended only to make the retry-and-rollback demonstration reproducible. Real pytest execution still occurs.

Afterward, run the baseline suite again to prove that rollback restored the repository:

```powershell
uv run python -m pytest tests -q
```

## Design Decisions

### Why LangGraph?

Software development workflows are not linear agent chains. They require persistent state, conditional routing, loops, retries, human interruptions, resumability, and multiple terminal states. LangGraph supplies these workflow primitives directly.

### Why not let the LLM write freely?

Development agents operate on high-impact resources. Unrestricted writes could affect unplanned files, credentials, configuration, security logic, or infrastructure. Deterministic validation keeps model-generated proposals inside an authorized plan and workspace.

### Why snapshot before implementation?

Neither implementation nor repair can guarantee improvement. Snapshots give the workflow transaction-like behavior: keep successful changes or restore the last stable state.

### Why limit retries?

Unlimited repair loops can consume resources, amplify defects, and drift from the original plan. A fixed retry budget makes autonomous behavior predictable and auditable.

### Why deterministic summaries?

Metrics and final summaries must reflect what actually happened. Deriving them from typed state and audit events prevents narrative inconsistency and makes outcomes verifiable.

## Engineering Summary

This project demonstrates a production-oriented pattern for agentic software delivery:

- LLMs perform semantic engineering reasoning.
- LangGraph provides stateful orchestration and human interrupts.
- Deterministic policies control permissions, execution, and outcomes.
- The Planner defines the maximum write scope.
- Human approval is required for governed changes.
- Tests—not the model—determine correctness.
- Repair is bounded and cannot escalate privileges.
- Rollback restores the repository when safe completion is impossible.
- Audit events, metrics, and summaries make every decision traceable.

The important result is not that the agent always succeeds. It is that success, rejection, repair, and failure all follow explicit, controlled, and recoverable paths.

## Final Verification Checklist

- [ ] `.env` and secrets are not committed
- [ ] Generated test artifacts are cleaned or intentionally ignored
- [ ] `workflow.mmd` matches the implemented graph
- [ ] All three scenarios are reproducible
- [ ] A rejected approval produces no writes
- [ ] Repairs remain inside Planner-authorized scope
- [ ] Exhausted retries trigger rollback
- [ ] Baseline tests pass after rollback
- [ ] The full test suite passes before delivery

## License

This repository is an interview and educational prototype. Add the appropriate license for the intended distribution before production use.
