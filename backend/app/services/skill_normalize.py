import re

# Canonical name -> set of known aliases. Matched case-insensitively after cleanup.
ALIASES: dict[str, set[str]] = {
    "react": {"react", "react.js", "reactjs", "react js"},
    "node": {"node", "node.js", "nodejs", "node js"},
    "javascript": {"javascript", "js", "es6", "ecmascript"},
    "typescript": {"typescript", "ts"},
    "python": {"python", "py"},
    "java": {"java", "core java", "j2ee"},
    "spring": {"spring", "spring boot", "springboot", "spring mvc"},
    "django": {"django"},
    "flask": {"flask"},
    "sql": {"sql", "mysql", "postgresql", "postgres", "mssql", "oracle sql"},
    "aws": {"aws", "amazon web services", "amazon aws"},
    "azure": {"azure", "microsoft azure"},
    "gcp": {"gcp", "google cloud", "google cloud platform"},
    "docker": {"docker"},
    "kubernetes": {"kubernetes", "k8s"},
    "machine learning": {"machine learning", "ml", "deep learning"},
    "data science": {"data science"},
    "tensorflow": {"tensorflow", "tf"},
    "pytorch": {"pytorch", "torch"},
    "git": {"git", "github", "gitlab"},
    "ci/cd": {"ci/cd", "cicd", "jenkins"},
    "testing": {"testing", "test automation", "selenium"},
}


def normalize_skill(name: str) -> str:
    n = (name or "").strip().lower()
    n = re.sub(r"[^a-z0-9+#./ ]", " ", n)
    n = re.sub(r"\s+", " ", n).strip()
    if not n:
        return ""
    for canonical, aliases in ALIASES.items():
        if n in aliases:
            return canonical
    return n
