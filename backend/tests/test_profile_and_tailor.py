from .conftest import SAMPLE_JD, SAMPLE_PROFILE


def test_profile_crud(client):
    r = client.get("/api/profile")
    assert r.status_code == 200
    r = client.put("/api/profile", json=SAMPLE_PROFILE)
    assert r.status_code == 200
    assert r.json()["basics"]["name"] == "Aditi Example"
    r = client.get("/api/profile")
    assert r.json()["basics"]["email"] == "aditi@example.com"


def test_tailor_requires_profile(client):
    r = client.post("/api/tailor", json={"jd_text": SAMPLE_JD, "company": "Acme", "role": "AI/ML Intern"})
    assert r.status_code == 400


def test_tailor_end_to_end(client):
    client.put("/api/profile", json=SAMPLE_PROFILE)
    r = client.post("/api/tailor", json={"jd_text": SAMPLE_JD, "company": "Acme", "role": "AI/ML Intern"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["match_score"] > 0
    assert body["match_label"] in ("Strong", "Partial", "Weak")
    assert "Python" in body["matched_keywords"]
    assert body["resume"]["basics"]["name"] == "Aditi Example"
    assert body["rewrite_mode"] == "reorder-only"  # dry-run: no LLM available
    assert body["ats"]["score"] >= 0
    # No fabrication: every bullet in the tailored resume must trace back to the profile.
    orig_bullets = set()
    for e in SAMPLE_PROFILE["experience"]:
        orig_bullets.update(e["bullets"])
    for p in SAMPLE_PROFILE["projects"]:
        orig_bullets.update(p["bullets"])
    for e in body["resume"]["experience"] + body["resume"]["projects"]:
        for b in e["bullets"]:
            assert b in orig_bullets

    vid = body["id"]
    r2 = client.get(f"/api/tailor/versions/{vid}")
    assert r2.status_code == 200
    # Viewing a saved version later must show the same matches/gaps as generation time,
    # not a blanked-out placeholder (regression check for the matched_keywords persistence bug).
    assert r2.json()["matched_keywords"] == body["matched_keywords"]
    assert r2.json()["gaps"] == body["gaps"]
    r3 = client.get("/api/tailor/versions")
    assert len(r3.json()) == 1


def test_export_pdf_and_docx(client):
    client.put("/api/profile", json=SAMPLE_PROFILE)
    body = client.post("/api/tailor", json={"jd_text": SAMPLE_JD, "company": "Acme", "role": "Intern"}).json()
    vid = body["id"]
    for ext, mime in ((".pdf", "application/pdf"), (".docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document")):
        r = client.get(f"/api/export/resume/{vid}{ext}")
        assert r.status_code == 200
        assert r.headers["content-type"].startswith(mime)
        assert len(r.content) > 500
        r2 = client.get(f"/api/export/cover-letter/{vid}{ext}")
        assert r2.status_code == 200
        assert len(r2.content) > 200
