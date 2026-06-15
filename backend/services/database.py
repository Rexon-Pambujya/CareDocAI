from __future__ import annotations
import json
import logging
from datetime import datetime
from typing import Any, Optional

import sqlalchemy
from sqlalchemy import Column, DateTime, Integer, JSON, String, Text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import Session, sessionmaker

from backend.config import get_settings
from backend.schemas import CareDocumentation, ValidationIssue

logger = logging.getLogger(__name__)
Base = declarative_base()


class DocumentationRecord(Base):
    __tablename__ = "care_documentation"

    id = Column(Integer, primary_key=True, autoincrement=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    resident_id = Column(String(128), nullable=False)
    shift_date = Column(String(64), nullable=True)
    llm_provider = Column(String(64), nullable=True)
    model_name = Column(String(128), nullable=True)
    transcript = Column(Text, nullable=False)
    structured_documentation = Column(JSON, nullable=False)
    validation_issues = Column(JSON, nullable=False)
    needs_review = Column(sqlalchemy.Boolean, nullable=False, default=False)
    latency_ms = Column(Integer, nullable=False)


class DatabaseService:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.engine: Optional[sqlalchemy.engine.Engine] = None
        self.SessionLocal: Optional[sessionmaker] = None
        self.enabled = False

        try:
            self.engine = sqlalchemy.create_engine(self.settings.database_url, future=True)
            self.SessionLocal = sessionmaker(bind=self.engine, autoflush=False, autocommit=False, future=True)
            self._create_tables()
            self.enabled = True
        except Exception as exc:
            logger.warning("Database unavailable, persistence disabled: %s", exc)
            self.engine = None
            self.SessionLocal = None
            self.enabled = False

    def _create_tables(self) -> None:
        if self.engine is None:
            return
        Base.metadata.create_all(self.engine)

    def save_documentation(
        self,
        doc: CareDocumentation,
        transcript: str,
        latency_ms: int,
        needs_review: bool,
        validation_issues: list[ValidationIssue],
    ) -> None:
        if not self.enabled or self.SessionLocal is None:
            logger.info("Skipping persistence because the database service is disabled.")
            return
        payload = {
            "resident_id": doc.resident_id,
            "shift_date": doc.shift_date,
            "llm_provider": self.settings.llm_provider,
            "model_name": self.settings.groq_model if self.settings.llm_provider.lower().strip() == "groq" else self.settings.llm_model,
            "transcript": transcript,
            "structured_documentation": doc.model_dump(),
            "validation_issues": [issue.model_dump() for issue in validation_issues],
            "needs_review": needs_review,
            "latency_ms": latency_ms,
        }

        if self.SessionLocal is None:
            logger.info("Skipping persistence because the database session is unavailable.")
            return

        with self.SessionLocal() as session:
            record = DocumentationRecord(**payload)
            session.add(record)
            session.commit()
            session.refresh(record)
            logger.debug("Saved documentation record id=%s", record.id)
