from app.models.schemas import Basics, ParsedJD, TailoredEntry, TailoredResume
from app.services.ats_checker import check
from app.services.resume_generator import is_safe_rewrite


def test_ats_flags_missing_contact_and_content():
    resume = TailoredResume(basics=Basics(name="", email="not-an-email"))
    report = check(resume)
    codes = {i.code for i in report.issues}
    assert "missing_name" in codes
    assert "bad_email" in codes
    assert "no_content" in codes
    assert report.score < 100


def test_ats_clean_resume_scores_high():
    resume = TailoredResume(
        basics=Basics(name="Jane Doe", email="jane@example.com", phone="9876543210", location="City"),
        summary="AI/ML engineer with a focus on retrieval-augmented generation.",
        experience=[TailoredEntry(heading="ML Intern", subheading="Acme", dates="Jun 2026 - Aug 2026",
                                   bullets=["Built a RAG pipeline that reduced latency by 40% using FAISS."])],
        skills=[{"category": "AI/ML", "items": ["Python", "PyTorch", "FAISS"]}],
    )
    report = check(resume, ParsedJD(required_skills=["Python", "FAISS"]))
    assert report.score >= 80
    assert "missing_required_keywords" not in {i.code for i in report.issues}


def test_fabrication_guard_rejects_invented_technology():
    original = "Built a web scraper in Python to collect pricing data."
    rewrite = "Built a distributed Kubernetes pipeline processing 10M events/day in Go."
    assert is_safe_rewrite(original, rewrite) is False


def test_fabrication_guard_accepts_faithful_rephrase():
    original = "Built a web scraper in Python to collect pricing data."
    rewrite = "Developed a Python-based scraper to gather pricing data."
    assert is_safe_rewrite(original, rewrite) is True


def test_fabrication_guard_rejects_new_numbers():
    original = "Improved test coverage from 60% to 75%."
    rewrite = "Improved test coverage from 60% to 95%."
    assert is_safe_rewrite(original, rewrite) is False


def test_cors_origins_normalizes_bare_hostnames(monkeypatch):
    from app.config import Settings

    s = Settings(cors_origins="career-copilot-frontend.onrender.com, https://example.com, http://localhost:8080")
    assert s.cors_list == [
        "https://career-copilot-frontend.onrender.com",
        "https://example.com",
        "http://localhost:8080",
    ]
