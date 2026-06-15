from __future__ import annotations
import json
import re
from typing import Any, Optional

from backend.config import get_settings
from backend.schemas import CareDocumentation, CareObservation


class LLMService:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.prompt_template = self._build_prompt_template()

    def extract(self, transcript: str) -> CareDocumentation:
        provider = self.settings.llm_provider.lower().strip()

        if provider == "groq":
            try:
                return self._extract_groq(transcript)
            except Exception:
                return self._fallback_extract(transcript)

        if provider == "openai":
            try:
                return self._extract_openai(transcript)
            except Exception:
                return self._fallback_extract(transcript)

        if provider == "ollama":
            try:
                return self._extract_ollama(transcript)
            except Exception:
                return self._fallback_extract(transcript)

        return self._fallback_extract(transcript)

    def _extract_groq(self, transcript: str) -> CareDocumentation:
        import groq

        api_key = self.settings.groq_api_key
        if not api_key:
            raise ValueError("GROQ_API_KEY not found. Set it in your environment or .env file.")

        client = groq.Groq(api_key=api_key)
        prompt = self.prompt_template.format(transcription=transcript)
        response = client.chat.completions.create(
            model=self.settings.groq_model,
            messages=[
                {"role": "system", "content": "Return only valid JSON matching the requested schema."},
                {"role": "user", "content": prompt},
            ],
            temperature=0.05,
            max_tokens=2048,
        )
        text = self._get_response_text(response)
        return self._parse_response(text, transcript)

    def _extract_openai(self, transcript: str) -> CareDocumentation:
        from openai import OpenAI

        client = OpenAI(api_key=self.settings.openai_api_key)
        prompt = self.prompt_template.format(transcription=transcript)
        response = client.chat.completions.create(
            model=self.settings.llm_model,
            messages=[{"role": "system", "content": "Return only valid JSON matching the requested schema."},
                      {"role": "user", "content": prompt}],
            temperature=0.0,
        )
        text = response.choices[0].message.content or "{}"
        return self._parse_response(text, transcript)

    def _extract_ollama(self, transcript: str) -> CareDocumentation:
        import requests

        prompt = self.prompt_template.format(transcription=transcript)
        payload = {
            "model": self.settings.llm_model,
            "messages": [
                {"role": "system", "content": "Return only valid JSON matching the requested schema."},
                {"role": "user", "content": prompt},
            ],
            "stream": False,
            "format": "json",
        }
        resp = requests.post(f"{self.settings.ollama_base_url}/api/chat", json=payload, timeout=60)
        resp.raise_for_status()
        data = resp.json()
        text = data.get("message", {}).get("content", "{}")
        return self._parse_response(text, transcript)

    def _get_response_text(self, response: Any) -> str:
        if isinstance(response, str):
            return response
        if hasattr(response, "choices") and response.choices:
            choice = response.choices[0]
            if hasattr(choice, "message") and choice.message is not None:
                return getattr(choice.message, "content", str(choice.message))
            return str(choice)
        if hasattr(response, "content"):
            return response.content
        if hasattr(response, "text"):
            return response.text
        return str(response)

    def _build_prompt_template(self) -> str:
        return """
You are a nursing care documentation assistant. Extract structured care information from the following transcription.

Instructions:
1. Extract all care activities, observations, medications, incidents, follow-up actions, and risk flags.
2. Use the schema exactly; do not add or remove top-level fields.
3. If data is missing, return empty lists or null values.
4. Keep values factual and do not hallucinate.

Transcription:
{transcription}

Return only JSON with keys: resident_id, resident_name, shift_date, care_activities, observations, medications, incidents, follow_up_actions, risk_flags, confidence, source_notes
""".strip()

    def _parse_response(self, text: str, transcript: str) -> CareDocumentation:
        cleaned = self._extract_json_block(text)
        raw = json.loads(cleaned)
        raw["source_notes"] = transcript
        return CareDocumentation.model_validate(raw)

    def _extract_json_block(self, text: str) -> str:
        text = text.strip()
        if text.startswith("{") and text.endswith("}"):
            return text
        match = re.search(r"\{.*\}", text, flags=re.DOTALL)
        if match:
            return match.group(0)
        return "{}"

    def _fallback_extract(self, transcript: str) -> CareDocumentation:
        lower = transcript.lower()

        medications = []
        for drug in ["paracetamol", "acetaminophen", "ibuprofen", "aspirin", "metformin", "insulin", "amoxicillin"]:
            if drug in lower:
                medications.append(drug.title())

        care_activities = []
        for phrase in ["hygiene", "repositioned", "fed", "toileting", "wound care", "vitals checked", "mobilized"]:
            if phrase in lower:
                care_activities.append(phrase)

        observations = []
        if "pain" in lower:
            observations.append(CareObservation(type="pain", detail="Pain mentioned in note", severity="medium"))
        if "fever" in lower or "temperature" in lower:
            observations.append(CareObservation(type="vital_signs", detail="Temperature/vitals referenced", severity="medium"))
        if "fall" in lower or "incident" in lower:
            observations.append(CareObservation(type="incident", detail="Possible incident mentioned", severity="high"))

        incidents = []
        if "fall" in lower:
            incidents.append("Fall mentioned")
        if "incident" in lower:
            incidents.append("Incident mentioned")

        follow_up = []
        if "monitor" in lower:
            follow_up.append("Monitor resident")
        if "call doctor" in lower or "doctor" in lower:
            follow_up.append("Escalate to doctor")

        risk_flags = []
        for flag in ["fall risk", "confusion", "agitated", "infection risk", "pressure sore"]:
            if flag in lower:
                risk_flags.append(flag)

        resident_id = "UNKNOWN"
        m = re.search(r"(resident|patient)\s*#?\s*([A-Z0-9\-]+)", transcript, flags=re.IGNORECASE)
        if m:
            resident_id = m.group(2)

        confidence = 0.38 if len(transcript) < 40 else 0.62
        if not care_activities:
            confidence -= 0.05
        if not observations:
            confidence -= 0.05

        return CareDocumentation(
            resident_id=resident_id,
            resident_name=None,
            shift_date=None,
            care_activities=care_activities,
            observations=observations,
            medications=medications,
            incidents=incidents,
            follow_up_actions=follow_up,
            risk_flags=risk_flags,
            confidence=max(0.05, min(0.9, confidence)),
            source_notes=transcript,
        )
