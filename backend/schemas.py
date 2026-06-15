from pydantic import BaseModel, Field, ConfigDict
from typing import Literal


class CareObservation(BaseModel):
    type: str = Field(..., examples=["vital_signs", "mobility", "nutrition", "pain", "skin"])
    detail: str
    severity: Literal["low", "medium", "high"] = "low"


class CareDocumentation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    resident_id: str
    resident_name: str | None = None
    shift_date: str | None = None
    care_activities: list[str] = Field(default_factory=list)
    observations: list[CareObservation] = Field(default_factory=list)
    medications: list[str] = Field(default_factory=list)
    incidents: list[str] = Field(default_factory=list)
    follow_up_actions: list[str] = Field(default_factory=list)
    risk_flags: list[str] = Field(default_factory=list)
    confidence: float = Field(ge=0.0, le=1.0, default=0.0)
    source_notes: str | None = None


class ValidationIssue(BaseModel):
    field: str
    message: str
    severity: Literal["info", "warning", "error"] = "warning"


class ProcessResponse(BaseModel):
    transcript: str
    structured_documentation: CareDocumentation
    validation_issues: list[ValidationIssue] = Field(default_factory=list)
    needs_review: bool = False
    latency_ms: int
    input_source: Literal["text", "audio", "unknown"] = "unknown"


class EvaluationItem(BaseModel):
    prediction: CareDocumentation
    ground_truth: CareDocumentation
    latency_ms: int = 0


class EvaluationSummary(BaseModel):
    samples: int
    field_accuracy: float
    completeness: float
    average_latency_ms: float
