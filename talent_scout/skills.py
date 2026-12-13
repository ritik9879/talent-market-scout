"""Skill canonicalisation (merge 'Postgres'/'PostgreSQL') and a deterministic lexicon fallback."""
from __future__ import annotations

import re

# canonical name -> aliases (lower-case)
_CANON: dict[str, list[str]] = {
    "SQL": ["sql", "t-sql", "tsql", "structured query language"],
    "PostgreSQL": ["postgres", "postgresql", "psql"],
    "MySQL": ["mysql"],
    "SQL Server": ["sql server", "mssql", "ms sql"],
    "Oracle": ["oracle", "oracle db"],
    "MongoDB": ["mongodb", "mongo"],
    "NoSQL": ["nosql"],
    "Python": ["python", "python3", "py"],
    "R": ["r"],
    "Java": ["java"],
    "JavaScript": ["javascript", "js", "ecmascript", "es6"],
    "TypeScript": ["typescript", "ts"],
    "C++": ["c++", "cpp"],
    "C#": ["c#", "csharp"],
    "Go": ["go", "golang"],
    ".NET": [".net", "dotnet", "asp.net"],
    "Node.js": ["node.js", "nodejs", "node"],
    "React": ["react", "react.js", "reactjs"],
    "Angular": ["angular", "angularjs"],
    "Vue": ["vue", "vue.js", "vuejs"],
    "Excel": ["excel", "ms excel", "microsoft excel", "advanced excel"],
    "Power BI": ["power bi", "powerbi", "power-bi"],
    "Tableau": ["tableau"],
    "Looker": ["looker", "looker studio", "data studio"],
    "Pandas": ["pandas"],
    "NumPy": ["numpy"],
    "Spark": ["spark", "pyspark", "apache spark"],
    "Hadoop": ["hadoop"],
    "Airflow": ["airflow", "apache airflow"],
    "dbt": ["dbt"],
    "Snowflake": ["snowflake"],
    "BigQuery": ["bigquery", "big query"],
    "Redshift": ["redshift"],
    "AWS": ["aws", "amazon web services"],
    "Azure": ["azure", "microsoft azure"],
    "GCP": ["gcp", "google cloud", "google cloud platform"],
    "Docker": ["docker"],
    "Kubernetes": ["kubernetes", "k8s"],
    "Terraform": ["terraform"],
    "CI/CD": ["ci/cd", "cicd", "ci cd", "continuous integration"],
    "Git": ["git", "github", "gitlab"],
    "Linux": ["linux", "unix"],
    "REST APIs": ["rest", "rest api", "rest apis", "restful", "restful apis"],
    "Machine Learning": ["machine learning", "ml"],
    "Deep Learning": ["deep learning"],
    "Statistics": ["statistics", "statistical analysis", "statistical modelling", "statistical modeling"],
    "Data Visualization": ["data visualization", "data visualisation", "dashboards", "dashboarding"],
    "ETL": ["etl", "elt", "data pipelines", "data pipeline"],
    "A/B Testing": ["a/b testing", "ab testing", "experimentation"],
    "Communication": ["communication", "communication skills", "stakeholder management"],
    "Project Management": ["project management", "pmp"],
    "Agile": ["agile", "scrum"],
    "Jira": ["jira"],
    "SAP": ["sap"],
    "Salesforce": ["salesforce"],
    "AutoCAD": ["autocad"],
    "Revit": ["revit"],
    "MATLAB": ["matlab"],
    "SolidWorks": ["solidworks"],
}

_AMBIGUOUS = {"r", "go", "py", "js", "ts", "rest", "node", "sap", "oracle"}  # too noisy for regex fallback
_ALIAS_TO_CANON: dict[str, str] = {}
for _canon, _aliases in _CANON.items():
    _ALIAS_TO_CANON[_canon.lower()] = _canon
    for _a in _aliases:
        _ALIAS_TO_CANON[_a] = _canon


def skill_key(raw: str) -> str:
    """Stable merge key: lower-case, alphanumerics plus + # . only."""
    return re.sub(r"[^a-z0-9+#.]", "", raw.lower())


_KEY_TO_CANON = {skill_key(a): c for a, c in _ALIAS_TO_CANON.items()}


def canonical(raw: str) -> tuple[str, str]:
    """Return (merge_key, display_name)."""
    cleaned = re.sub(r"\s+", " ", raw.strip().strip(".,;:()[]"))
    if not cleaned:
        return "", ""
    hit = _ALIAS_TO_CANON.get(cleaned.lower()) or _KEY_TO_CANON.get(skill_key(cleaned))
    if hit:
        return skill_key(hit), hit
    return skill_key(cleaned), cleaned


_LEX = sorted((a for a in _ALIAS_TO_CANON if a not in _AMBIGUOUS and len(a) > 1), key=len, reverse=True)
_LEX_RE = re.compile(
    r"(?<![A-Za-z0-9+#.])(" + "|".join(re.escape(a) for a in _LEX) + r")(?![A-Za-z0-9+#])", re.IGNORECASE
)


def lexicon_extract(text: str) -> list[str]:
    """Deterministic fallback used when the LLM fails on a batch."""
    found = {_ALIAS_TO_CANON[m.group(1).lower()] for m in _LEX_RE.finditer(text or "")}
    return sorted(found)
