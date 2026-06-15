from __future__ import annotations
from backend.schemas import CareDocumentation, ValidationIssue


class ValidationService:
    def validate(self, doc: CareDocumentation) -> tuple[list[ValidationIssue], bool, float]:
        issues: list[ValidationIssue] = []

        if doc.resident_id == "UNKNOWN":
            issues.append(ValidationIssue(field="resident_id", message="Resident ID could not be reliably identified.", severity="warning"))

        if not doc.care_activities:
            issues.append(ValidationIssue(field="care_activities", message="No care activities extracted.", severity="warning"))

        if not doc.observations:
            issues.append(ValidationIssue(field="observations", message="No observations extracted.", severity="warning"))

        if doc.confidence < 0.65:
            issues.append(ValidationIssue(field="confidence", message="Confidence is below review threshold.", severity="warning"))

        needs_review = any(issue.severity in {"warning", "error"} for issue in issues) or doc.confidence < 0.65

        completeness = self._compute_completeness(doc)
        score = self._compute_final_score(doc, completeness, len(issues))
        return issues, needs_review, score

    def _compute_completeness(self, doc: CareDocumentation) -> float:
        fields = [
            bool(doc.resident_id and doc.resident_id != "UNKNOWN"),
            bool(doc.care_activities),
            bool(doc.observations),
            bool(doc.medications is not None),
            bool(doc.incidents is not None),
            bool(doc.follow_up_actions is not None),
        ]
        return sum(fields) / len(fields)

    def _compute_final_score(self, doc: CareDocumentation, completeness: float, issue_count: int) -> float:
        score = (0.55 * doc.confidence) + (0.45 * completeness) - (0.06 * issue_count)
        return round(max(0.0, min(1.0, score)), 3)
