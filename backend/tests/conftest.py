import os
import sys
from pathlib import Path

os.environ.setdefault("LLM_DRY_RUN", "true")
os.environ.setdefault("EMBEDDING_BACKEND", "hashing")
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")
os.environ.setdefault("APP_PASSWORD", "")
os.environ.setdefault("SECRET_KEY", "test-secret")

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import db as db_module
from app.db import Base
from app.main import app


@pytest.fixture()
def client():
    # Fresh in-memory DB per test so tests don't leak state into each other.
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    TestSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    from app.models import orm  # noqa: F401
    Base.metadata.create_all(bind=engine)

    db_module.engine = engine
    db_module.SessionLocal = TestSession

    def override_get_db():
        s = TestSession()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[db_module.get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


SAMPLE_PROFILE = {
    "basics": {
        "name": "Aditi Example", "email": "aditi@example.com", "phone": "+91-9000000000",
        "location": "Bhubaneswar, India", "links": ["https://github.com/aditi"],
        "summary": "Final-year CS student specializing in AI/ML, building production-grade GenAI projects.",
    },
    "education": [{
        "institution": "GITA", "degree": "B.Tech", "field": "Computer Science", "start": "2023", "end": "2027",
        "gpa": "8.9", "details": ["Relevant coursework: Machine Learning, Real Time Systems"],
    }],
    "experience": [{
        "company": "KaStack Labs", "title": "AI/ML Engineer Intern", "location": "Remote",
        "start": "Aug 2026", "end": "Present",
        "bullets": [
            "Built a message triage system in Python using FastAPI and a rule-based priority engine.",
            "Implemented semantic search over support tickets using FAISS and sentence embeddings.",
        ],
    }],
    "projects": [{
        "name": "RAG Document Q&A", "link": "https://github.com/aditi/rag-qa",
        "tech": ["Python", "LangChain", "FAISS", "FastAPI"],
        "bullets": [
            "Built a RAG pipeline that answers questions over uploaded PDFs with cited sources.",
            "Reduced retrieval latency 40% by switching to FAISS IVF indexing.",
        ],
    }],
    "skills": [
        {"category": "Languages", "items": ["Python", "SQL", "JavaScript"]},
        {"category": "AI/ML", "items": ["PyTorch", "scikit-learn", "LangChain", "RAG", "FAISS"]},
    ],
    "certifications": ["AWS Cloud Practitioner"],
}

SAMPLE_JD = """
AI/ML Engineer Intern

We are looking for an AI/ML Engineer Intern to join our GenAI team.

Requirements:
- Strong Python programming skills
- Experience with PyTorch or TensorFlow
- Familiarity with RAG and vector databases such as FAISS or ChromaDB
- Understanding of LLMs and prompt engineering
- Good communication skills

Preferred:
- Experience with LangChain or LangGraph
- Exposure to FastAPI and REST APIs

Responsibilities:
- Build and evaluate retrieval-augmented generation pipelines
- Collaborate with the team to ship production ML features
- Write clean, tested Python code
"""
