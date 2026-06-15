from __future__ import annotations
from dataclasses import dataclass
from backend.schemas import CareDocumentation, EvaluationItem, EvaluationSummary


@dataclass
class FieldScore:
    exact_matches: int = 0
    total: int = 0

    @property
    def accuracy(self) -> float:
        return self.exact_matches / self.total if self.total else 0.0


class EvaluationService:
    def evaluate(self, items: list[EvaluationItem]) -> EvaluationSummary:
        if not items:
            return EvaluationSummary(samples=0, field_accuracy=0.0, completeness=0.0, average_latency_ms=0.0)

        field_score = FieldScore()
        completeness_scores: list[float] = []
        latencies: list[int] = []

        for item in items:
            predicted = item.prediction.model_dump()
            truth = item.ground_truth.model_dump()

            keys = [
                "resident_id",
                "resident_name",
                "shift_date",
                "care_activities",
                "medications",
                "incidents",
                "follow_up_actions",
                "risk_flags",
            ]
            for key in keys:
                field_score.total += 1
                if predicted.get(key) == truth.get(key):
                    field_score.exact_matches += 1

            completeness_scores.append(self._completeness(item.prediction))
            latencies.append(item.latency_ms)

        return EvaluationSummary(
            samples=len(items),
            field_accuracy=round(field_score.accuracy, 4),
            completeness=round(sum(completeness_scores) / len(completeness_scores), 4),
            average_latency_ms=round(sum(latencies) / len(latencies), 2),
        )

    def _completeness(self, doc: CareDocumentation) -> float:
        fields = [
            bool(doc.resident_id and doc.resident_id != "UNKNOWN"),
            bool(doc.care_activities),
            bool(doc.observations),
            bool(doc.medications is not None),
            bool(doc.incidents is not None),
            bool(doc.follow_up_actions is not None),
            doc.confidence > 0,
        ]
        return sum(fields) / len(fields)
