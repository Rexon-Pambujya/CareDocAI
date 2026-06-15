# CareDoc AI

CareDoc AI is a production-style starter for nursing care documentation automation. It combines audio transcription, natural language extraction, structured JSON validation, human review support, and evaluation tooling.

## What this project does

CareDoc AI is designed to take spoken nursing handover notes or typed care notes and turn them into validated structured documentation for follow-up, auditing, or downstream workflows.

Key capabilities:

- audio transcription via local Faster-Whisper/Whisper integration
- structured extraction from clinical text with LLMs
- support for multiple LLM providers (Groq, OpenAI, Ollama, mock fallback)
- optional backend API key protection with header-based auth
- CORS configuration for secure frontend integration
- Pydantic validation of extracted documentation
- confidence scoring and review flagging
- simple persistence layer and review/save workflow
- Streamlit demo UI with live health checks and auth requirement badge

## Architecture

The project is organized into a backend service and a UI layer.

### Components

- `backend/main.py`
  - FastAPI app exposing health, process, and evaluation endpoints
- `backend/services/pipeline.py`
  - end-to-end orchestration for ASR, LLM extraction, validation, and persistence
- `backend/services/asr.py`
  - audio transcription service using Faster-Whisper
- `backend/services/llm.py`
  - provider-neutral LLM extraction service supporting Groq/OpenAI/Ollama
- `backend/services/validation.py`
  - validation logic for structured documentation and review scoring
- `backend/services/database.py`
  - SQLAlchemy persistence layer for documentation records
- `backend/schemas.py`
  - Pydantic models for request/response payloads and care documentation schema
- `ui/streamlit_app.py`
  - Streamlit interface for demo, audio upload, review, and evaluation

### System diagram

```text
+-------------+      +-------------+      +-----------------+      +-----------------+
|  Streamlit   | ---> | FastAPI API | ---> | CareDocPipeline  | ---> | Persistence     |
|    UI        |      | /v1/process |      |                 |      | (SQLite/Postgres)|
+-------------+      +-------------+      +--------+--------+      +-----------------+
                                      |
                                      v
                                +------------+
                                |  ASR/ASR    |
                                |  Service    |
                                +------------+
                                      |
                                      v
                                +------------+
                                |  LLM        |
                                |  Service    |
                                +------------+
                                      |
                                      v
                                +-------------+
                                | Validation   |
                                | Service      |
                                +-------------+
```

## Quick start

### 1) Install dependencies

```bash
pip install -r requirements.txt
```

### 2) Configure environment

```bash
cp .env.example .env
```

Edit `.env` to set provider keys, backend auth, and database configuration.

Required production settings:

- `API_KEY=your_api_key_here`
- `ENABLE_CORS=true`
- `ALLOWED_ORIGINS=http://localhost:8501,http://localhost:8000`

Optional providers:

- `LLM_PROVIDER=openai`
- `OPENAI_API_KEY=...`
- `LLM_PROVIDER=ollama`
- `OLLAMA_BASE_URL=http://localhost:11434`
- `LLM_PROVIDER=groq`
- `GROQ_API_KEY=...`
- `LLM_MODEL=llama-3.3-70b-versatile`
- `GROQ_MODEL=llama-3.3-70b-versatile`

If no provider or API key is set, the demo falls back to a deterministic local extractor and the Streamlit sidebar shows `Auth optional`.

### 3) Run the API

```bash
uvicorn backend.main:app --reload --port 8000
```

### 4) Run the UI

```bash
streamlit run ui/streamlit_app.py
```

### 5) Try the demo

- Upload an audio file or paste a care note
- Check the sidebar for backend health and the `Auth required` / `Auth optional` badge
- Click `Process note`
- Review structured output, validation issues, and transcript
- Use the review tab to edit and save corrected JSON

## API endpoints

- `GET /health` — health check
- `POST /v1/process` — process transcript or audio input (supports API key auth when configured)
- `POST /v1/evaluate` — compare predictions against ground truth

## Production readiness checklist

This project is currently a demo/prototype. To make it production-ready, consider these steps:

1. Security and access control
   - add authentication and authorization for all endpoints
   - secure API keys and secrets with a vault or environment management system
   - enforce HTTPS/TLS on frontend and backend
   - add role-based access for reviewers, clinicians, and auditors
   - move from simple bearer API key auth to OAuth2 / JWT / identity provider integration for production

2. Data protection and compliance
   - add PHI data handling policies and audit logging
   - sanitize or tokenize sensitive patient identifiers
   - log access and changes to documentation records
   - validate against HIPAA, GDPR, or local healthcare regulations

3. Reliability and monitoring
   - add retries and circuit breakers for external LLM/audio services
   - add structured logging, tracing, and metrics
   - deploy with health checks, readiness probes, and autoscaling
   - add alerting for failed transcriptions or LLM errors

4. Architecture hardening
   - move persistence to managed Postgres or cloud database
   - use object storage for audio assets instead of local temp files
   - separate the UI into a production-grade frontend
   - isolate model / inference services behind a service layer

5. Testing and validation
   - add unit tests for endpoint and pipeline logic
   - add integration tests for audio upload and LLM extraction
   - add contract tests for API responses and schema validation
   - add performance tests for latency and throughput

## Future improvements

### Multi-agent workflow

To evolve CareDoc AI into a multi-agent system, consider:

- splitting responsibilities into separate agent roles
  - `ASR Agent` for audio transcription
  - `Extraction Agent` for structured information extraction
  - `Validation Agent` for clinical/format checks
  - `Review Agent` for human-in-the-loop corrections
- using an orchestrator or workflow engine to manage agent handoffs
- storing agent outputs and audit trail metadata separately
- adding a `planner` layer that chooses the best provider or model per note

### Adding OCR

OCR would extend the project to process scanned documents, photos, or PDF care notes:

1. add an OCR service module, e.g. `backend/services/ocr.py`
2. accept image/PDF uploads in the API
3. extract text from scanned content using Tesseract, AWS Textract, Azure OCR, or Google Vision
4. feed OCR text into the existing LLM extraction and validation pipeline
5. add document-type detection to choose between audio, text, or OCR paths

### Improving model robustness

- add a prompt/template manager for provider-specific output instructions
- add schema-aware output parsing and stricter JSON enforcement
- add a retriever or context manager for clinical reference data
- add post-processing to normalize medications, observations, and risk flags
- add fallback LLM behavior and provider switching logic

## How to improve this project

- improve the Streamlit UI into a production review dashboard with user auth
- add a database-backed task queue for long-running audio/LLM jobs
- add persistent storage for original audio and review artifacts
- make the backend configurable with a full `config.py` and environment profiles
- create Docker Compose or Kubernetes manifests for staging/production
- add a dedicated evaluation dashboard for label quality and drift

## Notes for healthcare use

This is a prototype for demonstration and engineering validation only. For real clinical deployment, do not use this code without proper security, compliance, and clinical review.
