from .conftest import SAMPLE_JD, SAMPLE_PROFILE


def test_application_crud_and_dashboard(client):
    r = client.post("/api/applications", json={"company": "Acme", "role": "AI/ML Intern", "status": "applied"})
    assert r.status_code == 200
    app_id = r.json()["id"]

    r = client.get("/api/applications")
    assert len(r.json()) == 1

    r = client.patch(f"/api/applications/{app_id}", json={"status": "interview"})
    assert r.json()["status"] == "interview"

    r = client.get("/api/applications/dashboard")
    d = r.json()
    assert d["total"] == 1
    assert d["by_status"]["interview"] == 1

    r = client.delete(f"/api/applications/{app_id}")
    assert r.json()["ok"] is True
    assert client.get("/api/applications").json() == []


def test_interview_ingest_and_questions(client):
    r = client.post("/api/interview/ingest", json={
        "text": "At Acme, the AI/ML intern interview had a coding round on FAISS-based retrieval, "
                "then a behavioral round about a time I handled conflicting feedback on a project. "
                "They also asked how I'd design a RAG system end to end.",
        "company": "Acme", "role": "AI/ML Intern", "source": "paste",
    })
    assert r.status_code == 200
    assert r.json()["ok"] is True

    r = client.post("/api/interview/questions", json={"jd_text": SAMPLE_JD, "company": "Acme", "role": "AI/ML Intern", "count": 6})
    assert r.status_code == 200
    qs = r.json()
    assert 1 <= len(qs) <= 6
    assert any(q["grounded"] for q in qs)


def test_interview_evaluate_and_session(client):
    client.put("/api/profile", json=SAMPLE_PROFILE)
    r = client.post("/api/interview/evaluate", json={
        "question": "Tell me about a RAG project you built.",
        "answer": "At my internship I built a RAG pipeline using LangChain and FAISS. The situation was slow "
                  "support-ticket search; my task was to speed it up. I implemented semantic search with FAISS "
                  "and the result was a 40% latency reduction.",
        "category": "behavioral",
    })
    assert r.status_code == 200
    fb = r.json()
    assert 0 <= fb["overall"] <= 10
    assert fb["mode"] == "heuristic"

    r2 = client.post("/api/interview/sessions", json={
        "company": "Acme", "role": "AI/ML Intern",
        "qa": [{"question": "Tell me about a RAG project.", "answer": "...", "feedback": fb}],
    })
    assert r2.status_code == 200
    assert r2.json()["overall_score"] == fb["overall"]
    assert len(client.get("/api/interview/sessions").json()) == 1
