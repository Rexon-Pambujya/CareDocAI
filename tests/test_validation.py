import os

os.environ["LLM_PROVIDER"] = "mock"
os.environ["DATABASE_URL"] = "sqlite:///:memory:"

from backend.services.pipeline import CareDocPipeline


def test_pipeline_with_transcript():
    pipeline = CareDocPipeline()
    result = pipeline.process(transcript="Resident 12 had hygiene and paracetamol. Monitor for fall risk.")

    assert result.transcript == "Resident 12 had hygiene and paracetamol. Monitor for fall risk."
    assert result.structured_documentation is not None
    assert result.structured_documentation.resident_id == "12"
    assert "paracetamol" in [m.lower() for m in result.structured_documentation.medications]
    assert isinstance(result.needs_review, bool)
