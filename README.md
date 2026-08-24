# Agentic SDLC URL Shortener

An interview prototype demonstrating a controlled, stateful, agentic Software Development Life Cycle implemented with LangGraph.

The system accepts an engineering requirement, analyzes an existing repository, designs the required architecture changes, creates an implementation plan, applies governed code modifications, executes tests, performs bounded self-repair, and rolls back unsafe or unsuccessful changes when necessary.

The project intentionally combines LLM-driven reasoning with deterministic execution controls.

---

## Overview

The goal of this project is to demonstrate how an agentic system can participate in a realistic software development lifecycle without granting unrestricted autonomy to the LLM.

The workflow supports:

- Greenfield and brownfield engineering requirements
- Ambiguous requirements
- Repository analysis
- Architecture design
- Task planning
- Human-in-the-loop clarification
- Human approval for governed changes
- Controlled file modifications
- Automated testing
- Failure analysis
- Bounded repair attempts
- Transactional rollback
- Validation
- Audit trails
- Workflow metrics
- Engineering summaries

The sample application is a FastAPI URL shortener, but the SDLC orchestration layer is designed to remain independent from URL-shortener-specific implementation details.

---

## Architecture

The repository contains two main concerns:

```text
agentic-sdlc-url-shortener/
|
|-- app/
|   `-- Brownfield application operated on by the SDLC workflow
|
|-- sdlc/
|   `-- Reusable Agentic SDLC orchestration layer
|
|-- tests/
|   |-- unit/
|   `-- integration/
|
|-- docs/
|-- main.py
|-- pyproject.toml
|-- README.md
`-- workflow.mmd
```

The `app/` directory represents the engineering workspace. The `sdlc/` directory contains the reusable LangGraph-based orchestration system.

This separation is intentional: the SDLC framework should be able to operate on another repository without embedding URL-shortener-specific logic into the graph.

---

## Agentic SDLC Workflow

The core workflow is implemented as a stateful LangGraph.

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
Architecture <-------- Clarification
  |                          ^
  | unresolved questions ---|
  v
Planning
  |
  v
Governance ---- approval required ----> Human Approval
  |                                         |       |
  | no approval                             |       `--> BLOCKED
  |                                         | approved
  `-----------------------------------------'
  |
  v
Implementation -- failure ----------------> Rollback
  |
  v
Testing -- pass --> Validation -----------> COMPLETED
  |
  | fail
  v
Failure Analysis -- unsafe/no scope ------> Rollback
  |
  v
Repair -- retry allowed ------------------> Testing
  |
  `-- retry limit reached ----------------> Rollback
```

The workflow is intentionally nonlinear. It contains conditional routing, retry loops, human interrupts, safe terminal states, recovery paths, and transactional rollback.

---

## Core Principle: Controlled Autonomy

The system does not allow an LLM to directly control the development environment without restrictions. Responsibilities are divided between semantic reasoning and deterministic enforcement.

### LLM responsibilities

Agents are used for:

- Understanding requirements
- Identifying ambiguities
- Analyzing repository structure
- Designing architecture changes
- Creating engineering tasks
- Generating implementation changes
- Generating requirement-specific tests
- Analyzing failures
- Proposing repairs

### Deterministic Python responsibilities

Python code controls:

- Filesystem boundaries
- Allowed target files
- File operation validation
- Protected paths
- Test execution
- Pass/fail decisions
- Retry limits
- Governance rules
- Human approval enforcement
- Repair scope
- Rollback
- Workflow metrics
- Audit logging
- Final engineering summaries

This division prevents the model from expanding its own privileges.

```text
LLM proposes.
Deterministic policy decides.
```

---

## State Management

The workflow uses a typed `SDLCState`. Important state fields include:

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

force_test_failure
status
```

LangGraph uses this state to preserve workflow context across agents, retries, human interrupts, and recovery paths.

---

## Agents and Workflow Stages

### Requirements Agent

The Requirements Agent converts the raw engineering request into a normalized representation. It identifies functional and non-functional requirements, ambiguities, assumptions, risk level, and whether clarification is required.

The workflow does not silently invent decisions when information is missing. It can request human clarification instead.

### Repository Analyzer

The Repository Analyzer inspects the existing application before changes are planned. It identifies architecture, relevant files, existing capabilities, affected components, existing flows, constraints, and repository risks.

This allows later agents to reason from the real brownfield repository rather than only from the user requirement.

### Architecture Agent

The Architecture Agent combines normalized requirements, repository analysis, and clarification history. It determines implementation gaps, affected and new components, data and API changes, risks, tradeoffs, and unresolved questions.

If unresolved questions remain, the graph routes to clarification. After the human response, architecture is evaluated again.

### Planning Agent

The Planner converts architecture gaps into executable engineering tasks.

```python
{
    "id": "task-1",
    "title": "...",
    "description": "...",
    "dependencies": [],
    "risk": "medium",
    "target_files": ["models/url.py"],
    "status": "pending",
}
```

The Planner also establishes the maximum filesystem scope for implementation. Downstream implementation and repair agents cannot arbitrarily expand that scope.

---

## Governance and Human-in-the-Loop

Engineering tasks are evaluated by deterministic governance policies. Examples of governed changes include high-risk tasks, database models, migrations, authentication and security areas, and sensitive database configuration.

Even if the Planner classifies a task as medium risk, the deterministic governance engine can still require approval because a target path is sensitive.

The workflow uses LangGraph interrupts for two human decisions:

1. **Clarification:** unresolved architecture questions are presented to a human, and the response is routed back into architecture evaluation.
2. **Approval:** governed tasks require an explicit decision before implementation. Rejection causes a safe stop before any code is changed.

Human approval and technical write authorization are separate controls. Approval does not override filesystem safety.

---

## Write Policy

Governance answers:

> Is human authorization required?

Write policy answers:

> Is this modification technically allowed?

Both must succeed.

The deterministic write policy validates:

- Repository-relative paths
- Workspace containment
- Planner-authorized files
- Concrete file targets
- Create/update semantics
- Prohibited secrets and environment files
- Protected directories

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

Implementation cannot modify files outside the Planner-authorized scope.

### Negative write-policy guardrail test

The repository includes an explicit negative unit test in:

```text
tests/unit/test_file_operations.py
```

The scenario is intentionally adversarial. The Planner authorizes only:

```text
services/url_service.py
```

but the implementation output attempts to modify:

```text
api/v1/urls.py
```

The test verifies that `validate_task_changes()` rejects the out-of-scope change with `ValueError` before any write is applied.

```text
Planner scope
     |
     v
services/url_service.py

Implementation proposes
     |
     v
api/v1/urls.py

Deterministic write policy
     |
     v
BLOCKED (ValueError)
```

This provides automated evidence for a central project invariant:

> The implementation agent cannot expand the Planner-authorized filesystem scope.

---

## Implementation and Transactional Safety

The Implementation Agent receives the workspace, task, architecture, and repository context. It returns structured file changes.

Before applying a change:

```text
Implementation Agent
        |
        v
validate_task_changes()
        |
        v
apply_changes()
```

Before implementation begins, the system creates a snapshot of files that may be modified. Existing files are recorded in `implementation_snapshot`; newly created paths are tracked in `implementation_created_files`.

This allows the entire implementation transaction to be reverted if the workflow ultimately fails.

---

## Automated Testing

Testing includes two categories:

### Existing regression tests

The existing project test suite is always executed.

### Requirement-specific generated test

The Testing Agent creates a test specifically for the engineering requirement. Generated tests are stored under:

```text
tests/integration/.sdlc_generated/<run_id>/
```

The LLM generates the requirement-specific test, but deterministic Python executes `pytest` and decides whether testing passed or failed. The LLM never determines its own test success.

### Current test baseline

Run the complete suite with:

```powershell
uv run python -m pytest tests -q
```

Expected result:

```text
.......... [100%]
10 passed
```

Run the write-policy guardrail test independently with:

```powershell
uv run python -m pytest tests/unit/test_file_operations.py -q
```

Expected result:

```text
. [100%]
1 passed
```

---

## Failure Analysis and Bounded Self-Repair

When tests fail, the Failure Analysis Agent receives the requirement, architecture, task plan, and test output. It identifies likely root causes, affected files, recommended actions, and whether repair is appropriate.

Affected files are filtered against Planner-authorized files before repair is allowed.

Repair is intentionally bounded:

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
    `------> Testing
```

After the retry limit is reached, the workflow rolls back. This prevents unlimited autonomous modification loops.

The repair agent cannot expand its own permissions. If failure analysis correctly identifies a root cause in a file the Planner did not authorize, the system prefers rollback over unauthorized repair.

---

## Rollback and Validation

Rollback restores the repository to its pre-implementation state. Existing modified files are restored from `implementation_snapshot`, and files created during implementation are deleted.

Rollback history records:

- Restored files
- Deleted files
- Retry count
- Rollback reason

A workflow may finish with `status = failed` while leaving the repository itself healthy.

Validation only succeeds after testing succeeds:

```text
Implementation
    |
    v
Testing
    |
    v
Validation
    |
    v
COMPLETED
```

If tests never succeed, validation is not marked successful.

---

## Observability

The workflow maintains a structured audit trail. Example events include:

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
implementation_started
implementation_snapshot_created
implementation_task_started
implementation_task_completed
implementation_finished
testing_started
requirement_test_generated
tests_executed
failure_analysis_started
failure_analysis_completed
repair_started
repair_completed
rollback_started
rollback_completed
validation_completed
workflow_completed
workflow_blocked
workflow_failed
```

Every event contains:

```python
{
    "event": "...",
    "timestamp": "...",
    "details": {...},
}
```

This provides traceability for engineering and governance decisions.

### Workflow metrics

Terminal workflows expose deterministic metrics such as:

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

Every terminal workflow also produces an engineering summary derived from actual workflow state rather than an LLM-generated narrative.

---

## Demonstrated Scenarios

### Scenario 1: Successful governed change

An engineering requirement is analyzed, planned, approved when required, implemented within the authorized scope, tested, validated, and completed.

```text
Requirement -> Analysis -> Architecture -> Plan -> Approval
            -> Implementation -> Tests pass -> Validation -> COMPLETED
```

### Scenario 2: Human rejection

A governed change reaches the approval interrupt and is rejected. The workflow ends safely before implementation.

```text
Governance -> Human rejection -> BLOCKED
```

### Scenario 3: Failed repair and rollback

Testing fails, failure analysis identifies a root cause, and bounded repair is attempted only within the authorized scope. If the issue cannot be safely repaired before the retry limit, the repository is rolled back.

```text
Testing -> Failure Analysis -> Repair -> Testing
                                  |
                                  `-> retry limit -> Rollback -> FAILED
```

---

## Running the Project

### Requirements

- Python 3.11+
- `uv`
- An OpenAI-compatible API configuration for LLM-backed workflow execution

### Install dependencies

```powershell
uv sync
```

### Configure the environment

Copy `.env.example` to `.env` and provide the required model configuration. Never commit `.env` or secrets.

### Run the tests

```powershell
uv run python -m pytest tests -q
```

### Run the application

```powershell
uv run uvicorn app.main:app --reload
```

### Run the SDLC demo

```powershell
uv run python -m sdlc.demo
```

See `main.py`, `sdlc/demo.py`, and the files under `docs/` for available workflow examples and architecture details.

---

## Design Decisions

### Why LangGraph?

An SDLC is not a simple linear chain. It requires conditional routing, retry loops, human interrupts, resumability, shared state, and terminal recovery paths. LangGraph makes those transitions explicit.

### Why deterministic policies around LLM output?

Model output is useful for semantic reasoning but should not be trusted as the enforcement mechanism. Filesystem scope, governance, retries, test results, and rollback are therefore controlled by deterministic code.

### Why bounded retries?

Unlimited repair loops increase cost, drift, and the probability of unrelated changes. A small retry budget demonstrates autonomous recovery while preserving a predictable safety boundary.

### Why rollback instead of widening scope?

Allowing an implementation or repair agent to authorize additional files for itself would violate controlled autonomy. When the authorized scope is insufficient, stopping or rolling back is safer than silently expanding permissions.

---

## Current Scope and Production Extensions

This repository is an interview prototype, not a production autonomous coding platform. Production hardening could include:

- Persistent LangGraph checkpoints and resume flows
- Isolated containers or ephemeral worktrees
- Stronger schema validation for model output
- Policy-as-code integrations
- Concurrency controls
- Secret scanning and dependency scanning
- Patch-based changes instead of whole-file writes
- Broader negative policy tests
- Rollback edge-case and crash-recovery tests
- Malformed LLM-output tests
- External audit sinks and dashboards
- Cost, latency, and token metrics
- Pull-request-based review and deployment workflows

The prototype focuses on the key invariant that makes agentic development defensible:

```text
Reasoning may be probabilistic.
Execution boundaries must be deterministic.
```

---

## Repository Documentation

- `docs/architecture.md` contains additional architecture details.
- `docs/decisions/ADR-001-separate-sdlc-and-application.md` records the decision to separate the reusable SDLC framework from the sample application.
- `workflow.mmd` contains the Mermaid workflow definition.

---

## Test Status

```text
.......... [100%]
10 passed
```

The baseline includes the negative write-policy guardrail test proving that an implementation proposal targeting a file outside the Planner-authorized scope is blocked deterministically.
