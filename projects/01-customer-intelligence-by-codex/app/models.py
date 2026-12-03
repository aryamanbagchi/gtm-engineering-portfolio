"""Public input and model-output contracts. Unknown fields are rejected."""
from typing import List, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Company(StrictModel):
    name: str = Field(min_length=1, max_length=120)
    audience: str = Field(default="", max_length=2000)
    context: str = Field(default="", max_length=4000)
    question: str = Field(default="Which customer concern deserves our next messaging experiment?", max_length=1000)


class SourceInput(StrictModel):
    title: str = Field(default="Untitled input", max_length=200)
    kind: Literal["homepage", "product_docs", "feedback", "discussion", "sample", "research_context", "service_brief", "sales_call", "proposal", "client_review", "deal_outcome"] = "feedback"
    text: str = Field(default="", max_length=16000)
    url: str = Field(default="", max_length=2000)
    published_at: str = Field(default="", max_length=40)
    collected_at: str = Field(default="", max_length=40)
    provenance: str = Field(default="User supplied; access and reuse rights not independently verified.", max_length=2000)
    synthetic: bool = False
    unit: Literal["feedback_item", "document"] = "feedback_item"
    # Group several posts from the same original page without pretending they are independent sources.
    collection_group: str = Field(default="", max_length=2000)
    deal_id: str = Field(default="", max_length=100)
    segment: str = Field(default="", max_length=200)
    visibility: Literal["public", "internal"] = "public"


class ImportBatch(StrictModel):
    items: List[dict] = Field(min_length=1, max_length=30)


class RunRequest(StrictModel):
    mode: Literal["local", "openai", "agent", "learning"] = "local"
    public_research: bool = True
    parent_run_id: Optional[str] = Field(default=None, max_length=80)
    finding_id: Optional[str] = Field(default=None, max_length=80)


class Citation(StrictModel):
    source_id: str
    quote: str = Field(min_length=12, max_length=2000)


class Finding(StrictModel):
    id: str
    category: Literal["problem", "desired_outcome", "buying_objection", "customer_language"]
    title: str
    interpretation: str
    evidence: List[Citation]
    counterevidence: List[Citation]
    qualification: str


class Opportunity(StrictModel):
    id: str
    finding_ids: List[str]
    title: str
    concern: str
    website_evidence: List[Citation]
    rationale: str
    experiment_type: Literal["headline", "FAQ", "messaging"]
    proposed_copy: str
    evaluation: str
    qualification: str


class ClaimCheck(StrictModel):
    claim: str
    customer_evidence: List[Citation]
    product_evidence: List[Citation]
    assessment: Literal["supported_by_supplied_product_text", "contradicted_by_supplied_product_text", "not_verified"]
    explanation: str


class AnalysisOutput(StrictModel):
    findings: List[Finding]
    opportunities: List[Opportunity]
    claim_checks: List[ClaimCheck]
    limitations: List[str]

