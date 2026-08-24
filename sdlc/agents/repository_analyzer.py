import os
from pathlib import Path

from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field


class RepositoryFile(BaseModel):
    path: str
    purpose: str
    relevant_symbols: list[str] = Field(default_factory=list)


class RepositoryAnalysis(BaseModel):
    summary: str
    architecture: str
    existing_flows: list[str] = Field(default_factory=list)
    relevant_files: list[RepositoryFile] = Field(default_factory=list)
    affected_components: list[str] = Field(default_factory=list)
    existing_capabilities: list[str] = Field(default_factory=list)
    constraints: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)


def _read_repository(workspace_path: str) -> str:
    root = Path(workspace_path)

    allowed_extensions = {
        ".py",
        ".toml",
        ".md",
        ".json",
        ".yaml",
        ".yml",
    }

    ignored_directories = {
        ".git",
        ".venv",
        "__pycache__",
        ".pytest_cache",
        "node_modules",
    }

    sections: list[str] = []

    for path in root.rglob("*"):
        if not path.is_file():
            continue

        if any(part in ignored_directories for part in path.parts):
            continue

        if path.suffix.lower() not in allowed_extensions:
            continue

        try:
            content = path.read_text(
                encoding="utf-8",
                errors="ignore",
            )
        except OSError:
            continue

        relative_path = path.relative_to(root)

        sections.append(
            f"""
FILE: {relative_path}

{content}
"""
        )

    return "\n".join(sections)


def analyze_repository(workspace_path: str, normalized_requirement: dict) -> RepositoryAnalysis:

    repository_content = _read_repository(workspace_path)

    model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

    llm = ChatOpenAI(
        model=model,
        temperature=0,
    )

    structured_llm = llm.with_structured_output(RepositoryAnalysis)

    prompt = f"""
You are a senior software engineer performing brownfield codebase analysis.

Your job is to understand the existing repository in relation to the
engineering requirement.

ENGINEERING REQUIREMENT:

{normalized_requirement}


REPOSITORY CONTENT:

{repository_content}


Analyze only what is actually present in the repository.

Return:

1. A concise summary of the repository.
2. The existing architecture.
3. Files relevant to the requirement.
4. Important classes, functions, routes, models, or symbols in those files.
5. Existing capabilities related to the requirement.
6. Components likely affected by the requested change.
7. Existing constraints.
8. Important implementation risks.

Rules:

- Do not invent files, classes, APIs, databases, or infrastructure.
- Do not propose a solution yet.
- Do not redesign the system.
- Do not introduce new technologies.
- Distinguish existing behavior from requested behavior.
- Prefer evidence from the actual code.
- Ignore unrelated files.

Identify important existing execution flows related to the requirement.

For example:
- which function calls which repository method
- which API route invokes which service
- where the requested behavior already occurs

Do not infer a gap if the current execution flow already implements the behavior.

"""

    return structured_llm.invoke(prompt)

