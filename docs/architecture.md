# Architecture

## Scope

The repository contains two intentionally separated concerns:

1. `app/`: the URL Shortener application.
2. `sdlc/`: the agentic software-development lifecycle orchestrator.

This separation is essential because the orchestrator must be able to reason about and modify an application without being tightly coupled to its domain implementation.

## Application Architecture

```text
Client
  |
  v
FastAPI Routes
  |
  v
URLService
  |
  v
URLRepository
  |
  v
SQLAlchemy
  |
  v
SQLite
```

### Responsibilities

- API layer: HTTP validation and response mapping.
- Service layer: domain/business behavior.
- Repository layer: persistence operations.
- Models: SQLAlchemy entities.
- Schemas: Pydantic API contracts.

## SDLC Architecture Foundation

```text
START
  |
  v
Requirements
  |
  v
Architecture
  |
  v
Planner
  |
  v
Implementation
  |
  v
Testing
  |
  v
Validation
  |
  v
END
```

The first version is intentionally linear. Subsequent phases replace this with:

- conditional routing
- explicit dependency scheduling
- parallel execution
- human approval interrupts
- retry loops
- rollback
- safe stop
- audit logging
- dynamic replanning

## Architectural Principle

Use LLM reasoning only where interpretation or engineering judgment is required. Use deterministic code for policies, test execution, retries, metrics, Git operations, and safety controls wherever possible.
