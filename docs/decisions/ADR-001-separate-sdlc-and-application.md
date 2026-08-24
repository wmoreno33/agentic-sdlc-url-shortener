# ADR-001: Separate SDLC orchestration from the application

## Status

Accepted.

## Context

The interview requires an agentic SDLC system that can operate on both greenfield and brownfield codebases.

## Decision

Keep the URL Shortener application under `app/` and the orchestration platform under `sdlc/`.

## Consequences

Advantages:

- Clear architectural boundaries.
- Easier brownfield analysis.
- The orchestrator can evolve independently.
- Application tests remain independent from agent behavior.

Trade-off:

- Slightly more project structure for a small prototype.
