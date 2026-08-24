import os

from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field


class RequirementsAnalysis(BaseModel):
    summary: str
    functional_requirements: list[str] = Field(default_factory=list)
    non_functional_requirements: list[str] = Field(default_factory=list)
    ambiguities: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    risk_level: str = Field(
        description="One of: low, medium, high"
    )
    needs_clarification: bool


def analyze_requirements(requirement: str) -> RequirementsAnalysis:
    model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

    llm = ChatOpenAI(
        model=model,
        temperature=0,
    )

    structured_llm = llm.with_structured_output(
        RequirementsAnalysis
    )

    prompt = f"""
    You are a senior software requirements engineer.

    Analyze the following engineering requirement:

    {requirement}

    Return:

    1. A concise normalized summary.
    2. Explicit functional requirements.
    3. Explicit non-functional requirements.
    4. Important ambiguities.
    5. Assumptions that require confirmation.
    6. Risk level: low, medium, or high.
    7. needs_clarification=true only when missing information prevents
    safe architecture or implementation decisions.

    Rules:

    - Do not invent business requirements.
    - Do not invent compliance requirements.
    - Do not introduce GDPR, HIPAA, SOC2, authentication, scalability,
    availability targets, infrastructure, or technologies unless they
    are explicitly stated or clearly required by the requirement.
    - Do not convert possible implementation details into requirements.
    - When information is unknown, put it under ambiguities instead of
    making assumptions.
    - Prefer the minimum interpretation necessary to satisfy the request.

    - Extract only requirements explicitly stated or minimally implied.
    - Do not invent analytics dimensions such as timestamp, user agent,
    IP address, referrer, geolocation, device data, or event history.
    - Do not require new endpoints unless explicitly requested.
    - Do not require new storage if the existing repository may already
    satisfy the requirement.
    - Unknown details belong in ambiguities.
    - Prefer the smallest valid interpretation of the requirement.


    """

    return structured_llm.invoke(prompt)

