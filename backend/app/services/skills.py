"""Skill vocabulary + matching helpers used by the JD parser, matcher and fabrication guard."""
from __future__ import annotations

import re

# canonical name -> aliases (all lowercase). Canonical names are what we display.
_RAW: dict[str, list[str]] = {
    "Python": ["python", "python3"], "Java": ["java"], "JavaScript": ["javascript", "js", "ecmascript"],
    "TypeScript": ["typescript"], "C++": ["c++", "cpp"], "C": [], "C#": ["c#", "csharp"], "Go": ["golang"],
    "Rust": ["rust"], "SQL": ["sql"], "Scala": ["scala"], "Kotlin": ["kotlin"], "Swift": ["swift"],
    "R": [], "Bash": ["bash", "shell scripting"],
    "PyTorch": ["pytorch", "torch"], "TensorFlow": ["tensorflow"], "Keras": ["keras"],
    "scikit-learn": ["scikit-learn", "sklearn", "scikit learn"], "Hugging Face": ["hugging face", "huggingface", "transformers"],
    "LangChain": ["langchain"], "LangGraph": ["langgraph"], "LlamaIndex": ["llamaindex", "llama index"],
    "OpenAI API": ["openai api", "openai"], "Anthropic API": ["anthropic api", "claude api"],
    "RAG": ["rag", "retrieval augmented generation", "retrieval-augmented generation"],
    "LLMs": ["llm", "llms", "large language model", "large language models"],
    "Generative AI": ["generative ai", "genai", "gen ai"],
    "Prompt Engineering": ["prompt engineering", "prompt design"],
    "Fine-tuning": ["fine-tuning", "fine tuning", "finetuning", "lora", "qlora", "peft"],
    "Vector Databases": ["vector database", "vector databases", "vector store", "vector db"],
    "FAISS": ["faiss"], "ChromaDB": ["chromadb", "chroma"], "Pinecone": ["pinecone"], "Weaviate": ["weaviate"],
    "Embeddings": ["embedding", "embeddings"],
    "NLP": ["nlp", "natural language processing"], "Computer Vision": ["computer vision", "cv"],
    "Deep Learning": ["deep learning"], "Machine Learning": ["machine learning", "ml"],
    "Reinforcement Learning": ["reinforcement learning", "rlhf"],
    "MLOps": ["mlops", "ml ops"], "Model Deployment": ["model deployment", "model serving"],
    "Pandas": ["pandas"], "NumPy": ["numpy"], "OpenCV": ["opencv"], "Spark": ["spark", "pyspark"],
    "FastAPI": ["fastapi"], "Flask": ["flask"], "Django": ["django"], "Node.js": ["node.js", "nodejs", "node"],
    "React": ["react", "react.js", "reactjs"], "Next.js": ["next.js", "nextjs"], "Spring Boot": ["spring boot", "spring"],
    "REST APIs": ["rest api", "rest apis", "restful", "restful api", "restful apis", "rest"], "GraphQL": ["graphql"],
    "gRPC": ["grpc"], "Microservices": ["microservices", "microservice"],
    "PostgreSQL": ["postgresql", "postgres"], "MySQL": ["mysql"], "MongoDB": ["mongodb", "mongo"],
    "Redis": ["redis"], "Kafka": ["kafka"], "Elasticsearch": ["elasticsearch", "opensearch"],
    "SQLite": ["sqlite"], "Supabase": ["supabase"],
    "Docker": ["docker", "containerization"], "Kubernetes": ["kubernetes", "k8s"],
    "AWS": ["aws", "amazon web services"], "GCP": ["gcp", "google cloud"], "Azure": ["azure"],
    "CI/CD": ["ci/cd", "cicd", "continuous integration", "github actions", "jenkins"],
    "Git": ["git", "github", "gitlab"], "Linux": ["linux", "unix"], "Terraform": ["terraform"],
    "Data Structures": ["data structures", "dsa"], "Algorithms": ["algorithms", "algorithm"],
    "System Design": ["system design", "distributed systems"], "OOP": ["oop", "object-oriented", "object oriented"],
    "Testing": ["unit testing", "pytest", "test-driven", "tdd", "integration testing"],
    "Agile": ["agile", "scrum"], "HTML": ["html", "html5"], "CSS": ["css", "css3"],
    "Evaluation": ["model evaluation", "evals", "llm evaluation"],
    "Data Pipelines": ["data pipeline", "data pipelines", "etl"],
    "A/B Testing": ["a/b testing", "ab testing", "experimentation"],
    "Communication": ["communication skills", "communication"], "Teamwork": ["teamwork", "collaboration", "cross-functional"],
}

# alias -> canonical
ALIASES: dict[str, str] = {}
for canon, al in _RAW.items():
    ALIASES[canon.lower()] = canon
    for a in al:
        ALIASES[a.lower()] = canon

_SOFT = {"Communication", "Teamwork"}


def _pattern(term: str) -> re.Pattern:
    # word-ish boundaries that also work for c++, c#, node.js, ci/cd
    return re.compile(r"(?<![a-z0-9+#])" + re.escape(term) + r"(?![a-z0-9+#])", re.IGNORECASE)


_PATTERNS = {a: _pattern(a) for a in ALIASES}


def find_skills(text: str) -> list[str]:
    """Canonical skills mentioned in text, in order of first appearance."""
    hits: dict[str, int] = {}
    for alias, canon in ALIASES.items():
        m = _PATTERNS[alias].search(text)
        if m and (canon not in hits or m.start() < hits[canon]):
            hits[canon] = m.start()
    return [c for c, _ in sorted(hits.items(), key=lambda kv: kv[1])]


def canonicalize(term: str) -> str:
    return ALIASES.get(term.strip().lower(), term.strip())


def is_soft(skill: str) -> bool:
    return skill in _SOFT


def tech_terms(text: str) -> set[str]:
    return {s for s in find_skills(text) if not is_soft(s)}
