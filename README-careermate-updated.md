# CareerMate

**Live Website:** https://careermate-frontend-929w.onrender.com

A personal AI-powered career preparation platform that helps you build a
master profile, tailor resumes to job descriptions, prepare for
interviews, and track job applications.

## Features

-   **Master Profile** --- Store your education, experience, projects,
    skills, and certifications in one place.
-   **Resume Tailoring** --- Match your profile to a job description and
    generate a tailored resume and cover letter.
-   **ATS Checker** --- Review keyword coverage and common resume
    formatting issues.
-   **Resume Export** --- Download resumes as PDF or DOCX.
-   **Interview Preparation** --- Practice questions and get structured
    feedback on your answers.
-   **Application Tracker** --- Manage applications, statuses, notes,
    and progress from one dashboard.

CareerMate helps prepare application materials; it does **not**
automatically apply for jobs.

## Tech Stack

-   **Frontend:** HTML, CSS, JavaScript
-   **Backend:** Python, FastAPI
-   **Database:** PostgreSQL (Neon)
-   **AI & Retrieval:** LLM integration, embeddings, FAISS-based RAG
-   **Deployment:** Render

## Project Structure

``` text
CareerMate/
├── backend/       # FastAPI app, services, API routes and tests
├── frontend/      # HTML, CSS, JavaScript interface
└── infra/         # Docker configuration
```

## Run Locally

**1. Start the backend**

``` bash
cd backend
python -m venv .venv
# Activate the virtual environment
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

**2. Start the frontend** in a second terminal:

``` bash
cd frontend
python -m http.server 8080
```

Open `http://localhost:8080`. Configure the backend URL and required
environment variables before running.

## Notes

-   CareerMate uses a single-user password login.
-   Interview practice works best after adding relevant interview
    experiences.
-   ATS and match scores are guidance, not guarantees of recruiter or
    ATS outcomes.
-   Company and role research is based on model knowledge, not live web
    search.
