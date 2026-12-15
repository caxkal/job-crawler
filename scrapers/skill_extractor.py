"""Extract recognizable skills from job descriptions."""

import re


SKILLS = {
    "Python": ("python",), "Java": ("java",), "JavaScript": ("javascript",),
    "TypeScript": ("typescript",), "C++": ("c++",), "C#": ("c#",),
    "Go": ("golang",), "Rust": ("rust",), "Ruby": ("ruby",), "PHP": ("php",),
    "Kotlin": ("kotlin",), "Swift": ("swift",), "Scala": ("scala",),
    "SQL": ("sql",), "HTML": ("html",), "CSS": ("css",),
    "React": ("react", "react.js", "reactjs"), "Angular": ("angular",),
    "Vue.js": ("vue.js", "vuejs"), "Node.js": ("node.js", "nodejs"),
    ".NET": (".net",), "Spring": ("spring", "spring boot"),
    "Django": ("django",), "Flask": ("flask",), "FastAPI": ("fastapi",),
    "AWS": ("aws", "amazon web services"), "Azure": ("azure",),
    "Google Cloud": ("google cloud", "gcp"), "Kubernetes": ("kubernetes", "k8s"),
    "Docker": ("docker",), "Terraform": ("terraform",), "Ansible": ("ansible",),
    "Linux": ("linux",), "Git": ("git",), "CI/CD": ("ci/cd",),
    "Jenkins": ("jenkins",), "GitHub Actions": ("github actions",),
    "PostgreSQL": ("postgresql", "postgres"), "MySQL": ("mysql",),
    "MongoDB": ("mongodb",), "Redis": ("redis",), "Kafka": ("kafka",),
    "Elasticsearch": ("elasticsearch",), "Snowflake": ("snowflake",),
    "Databricks": ("databricks",), "Spark": ("apache spark",),
    "GraphQL": ("graphql",), "REST APIs": ("rest api", "rest apis", "restful api", "restful apis"),
    "Microservices": ("microservices",), "Distributed systems": ("distributed systems",),
    "System design": ("system design",), "Machine learning": ("machine learning",),
    "Deep learning": ("deep learning",), "Natural language processing": ("natural language processing", "nlp"),
    "Generative AI": ("generative ai", "genai"), "LLMs": ("large language models", "llms", "llm"),
    "PyTorch": ("pytorch",), "TensorFlow": ("tensorflow",),
    "Agile": ("agile",), "Scrum": ("scrum",),
    "Leadership": ("leadership",), "People management": ("people management", "managing people"),
    "Mentoring": ("mentoring", "mentorship"), "Stakeholder management": ("stakeholder management",),
}


def extract_skills(description: str):
    skills = []
    for label, aliases in SKILLS.items():
        if any(re.search(r'(?<!\w)' + re.escape(alias) + r'(?!\w)', description or '', re.IGNORECASE)
               for alias in aliases):
            skills.append(label)
    return skills