"""
OPTIO Skill Taxonomy & Alias Normalization Registry
Version: 2.1.0

Rules:
1. Canonical naming with standardized capitalization (e.g. "React", "Node.js", "PostgreSQL").
2. Exact technical aliases mapped to canonical skill (e.g. "reactjs", "react.js" -> "React").
3. Anti-conflation: unrelated technologies are strictly separated:
   - Java != JavaScript
   - C++ != C != C#
   - React != React Native
   - SQL != NoSQL
   - Python != PyTorch
4. Explicit category assignment for balanced domain gap analysis.
"""
from __future__ import annotations

import re
from typing import Dict, List, Set, Optional

TAXONOMY_VERSION = "2.1.0"

# ── Categorized Canonical Skills ─────────────────────────────────────────────

CATEGORIZED_SKILLS: Dict[str, List[str]] = {
    "Programming Languages": [
        "Python", "JavaScript", "TypeScript", "Java", "C++", "C#", "C", "Go",
        "Rust", "Ruby", "PHP", "Swift", "Kotlin", "Scala", "R", "Dart", "SQL",
        "Shell Scripting", "Bash", "HTML", "CSS", "MATLAB", "Perl"
    ],
    "Frameworks & Libraries": [
        "React", "Node.js", "Express.js", "Next.js", "Vue.js", "Angular",
        "Spring Boot", "Django", "Flask", "FastAPI", "ASP.NET", "Laravel",
        "Ruby on Rails", "NestJS", "Redux", "GraphQL", "Tailwind CSS",
        "Bootstrap", "jQuery", "PyTorch", "TensorFlow", "Keras", "Scikit-Learn",
        "Pandas", "NumPy", "OpenCV", "Hugging Face"
    ],
    "Cloud & DevOps": [
        "AWS", "Azure", "GCP", "Docker", "Kubernetes", "Terraform", "Ansible",
        "Jenkins", "GitHub Actions", "GitLab CI", "CI/CD", "Linux", "Nginx",
        "Apache", "Prometheus", "Grafana", "OpenTelemetry", "CloudFormation",
        "Helm", "Serverless"
    ],
    "Databases & Storage": [
        "PostgreSQL", "MySQL", "MongoDB", "Redis", "Elasticsearch", "DynamoDB",
        "SQLite", "Cassandra", "MariaDB", "Oracle Database", "Firebase",
        "Supabase", "Neo4j", "Snowflake", "BigQuery"
    ],
    "Architecture & Methodologies": [
        "Microservices", "REST APIs", "gRPC", "Event-Driven Architecture",
        "System Design", "Distributed Systems", "Data Structures and Algorithms", "Algorithms",
        "Object-Oriented Programming", "Design Patterns", "Agile", "Scrum", "TDD", "Clean Code",
        "OAuth 2.0", "JWT"
    ],
    "AI / ML & Data Science": [
        "Machine Learning", "Deep Learning", "Artificial Intelligence",
        "Natural Language Processing", "Computer Vision", "Large Language Models",
        "RAG", "LangChain", "Vector Databases", "Data Engineering",
        "Apache Spark", "Apache Kafka"
    ],
    "Testing & Quality": [
        "Unit Testing", "Integration Testing", "Jest", "Cypress", "Selenium",
        "Playwright", "Mocha", "Pytest", "JUnit", "Postman"
    ],
    "Tools & Platforms": [
        "Git", "GitHub", "GitLab", "Jira", "Postman", "VS Code", "Vite", "Webpack"
    ],
    "Soft Skills & Leadership": [
        "Problem Solving", "Communication", "Leadership", "Team Collaboration",
        "Critical Thinking", "Project Management", "Time Management", "Mentoring"
    ]
}

# ── Explicit Canonical Alias Map ─────────────────────────────────────────────
# Maps lower-cased and common variations to canonical skill names

SKILL_ALIASES: Dict[str, str] = {
    # React variations
    "react": "React",
    "react.js": "React",
    "reactjs": "React",
    "react js": "React",
    
    # Node variations
    "node": "Node.js",
    "node.js": "Node.js",
    "nodejs": "Node.js",
    "node js": "Node.js",
    
    # Express variations
    "express": "Express.js",
    "express.js": "Express.js",
    "expressjs": "Express.js",
    "express js": "Express.js",
    
    # Next.js
    "next": "Next.js",
    "next.js": "Next.js",
    "nextjs": "Next.js",
    "next js": "Next.js",
    
    # Vue
    "vue": "Vue.js",
    "vue.js": "Vue.js",
    "vuejs": "Vue.js",
    "vue js": "Vue.js",
    
    # Angular
    "angular": "Angular",
    "angular.js": "Angular",
    "angularjs": "Angular",
    "angular 2+": "Angular",
    
    # TypeScript & JavaScript
    "typescript": "TypeScript",
    "ts": "TypeScript",
    "javascript": "JavaScript",
    "js": "JavaScript",
    "es6": "JavaScript",
    "ecmascript": "JavaScript",
    
    # Python
    "python": "Python",
    "python3": "Python",
    "py": "Python",
    
    # Go / Golang
    "golang": "Go",
    "go lang": "Go",
    "go": "Go",
    
    # Java & Spring
    "java": "Java",
    "core java": "Java",
    "spring": "Spring Boot",
    "springboot": "Spring Boot",
    "spring boot": "Spring Boot",
    "spring framework": "Spring Boot",
    
    # C family (Strict separation)
    "c++": "C++",
    "cpp": "C++",
    "c plus plus": "C++",
    "c#": "C#",
    "csharp": "C#",
    "c sharp": "C#",
    "c": "C",
    
    # SQL & Databases
    "sql": "SQL",
    "structured query language": "SQL",
    "advanced sql": "SQL",
    "postgres": "PostgreSQL",
    "postgresql": "PostgreSQL",
    "postgres sql": "PostgreSQL",
    "postgresql database": "PostgreSQL",
    "mysql": "MySQL",
    "mongodb": "MongoDB",
    "mongo": "MongoDB",
    "mongo db": "MongoDB",
    "redis": "Redis",
    "redis cache": "Redis",
    "elasticsearch": "Elasticsearch",
    "elastic search": "Elasticsearch",
    
    # Cloud
    "aws": "AWS",
    "amazon web services": "AWS",
    "aws cloud": "AWS",
    "azure": "Azure",
    "microsoft azure": "Azure",
    "gcp": "GCP",
    "google cloud": "GCP",
    "google cloud platform": "GCP",
    
    # DevOps & Containers
    "docker": "Docker",
    "docker containers": "Docker",
    "containerization": "Docker",
    "k8s": "Kubernetes",
    "kubernetes": "Kubernetes",
    "terraform": "Terraform",
    "ci/cd": "CI/CD",
    "ci / cd": "CI/CD",
    "continuous integration": "CI/CD",
    "continuous deployment": "CI/CD",
    "continuous delivery": "CI/CD",
    "continuous integration and continuous delivery": "CI/CD",
    "continuous integration/continuous deployment": "CI/CD",
    
    # APIs & Web Services
    "rest": "REST APIs",
    "rest api": "REST APIs",
    "rest apis": "REST APIs",
    "restful": "REST APIs",
    "restful api": "REST APIs",
    "restful apis": "REST APIs",
    "restful web services": "REST APIs",
    "graphql": "GraphQL",
    "gql": "GraphQL",
    "grpc": "gRPC",
    
    # Styling
    "tailwind": "Tailwind CSS",
    "tailwindcss": "Tailwind CSS",
    "tailwind css": "Tailwind CSS",
    "bootstrap": "Bootstrap",
    "html": "HTML",
    "html5": "HTML",
    "css": "CSS",
    "css3": "CSS",
    "sass": "CSS",
    "scss": "CSS",
    
    # Architecture & Fundamentals
    "oop": "Object-Oriented Programming",
    "oops": "Object-Oriented Programming",
    "object-oriented programming": "Object-Oriented Programming",
    "object oriented programming": "Object-Oriented Programming",
    "data structures": "Data Structures and Algorithms",
    "data structures and algorithms": "Data Structures and Algorithms",
    "data structures & algorithms": "Data Structures and Algorithms",
    "dsa": "Data Structures and Algorithms",
    "algorithms": "Algorithms",
    "microservices": "Microservices",
    "microservice": "Microservices",
    "microservice architecture": "Microservices",
    "microservices architecture": "Microservices",
    "system design": "System Design",
    "distributed systems": "Distributed Systems",
    "tdd": "TDD",
    "test-driven development": "TDD",
    "test driven development": "TDD",
    "agile": "Agile",
    "agile methodology": "Agile",
    "scrum": "Scrum",
    
    # AI & ML
    "machine learning": "Machine Learning",
    "ml": "Machine Learning",
    "deep learning": "Deep Learning",
    "dl": "Deep Learning",
    "artificial intelligence": "Artificial Intelligence",
    "ai": "Artificial Intelligence",
    "nlp": "Natural Language Processing",
    "natural language processing": "Natural Language Processing",
    "llm": "Large Language Models",
    "llms": "Large Language Models",
    "large language models": "Large Language Models",
    "rag": "RAG",
    "retrieval augmented generation": "RAG",
    "retrieval-augmented generation": "RAG",
    "pytorch": "PyTorch",
    "tensorflow": "TensorFlow",
    "tf": "TensorFlow",
    "keras": "Keras",
    "scikit-learn": "Scikit-Learn",
    "sklearn": "Scikit-Learn",
    "pandas": "Pandas",
    "numpy": "NumPy",
    "kafka": "Apache Kafka",
    "apache kafka": "Apache Kafka",
    "spark": "Apache Spark",
    "apache spark": "Apache Spark",
    "langchain": "LangChain",
    "vector db": "Vector Databases",
    "vector databases": "Vector Databases",
    
    # Testing
    "unit test": "Unit Testing",
    "unit tests": "Unit Testing",
    "unit testing": "Unit Testing",
    "integration test": "Integration Testing",
    "integration tests": "Integration Testing",
    "integration testing": "Integration Testing",
    "jest": "Jest",
    "pytest": "Pytest",
    "junit": "JUnit",
    "cypress": "Cypress",
    "playwright": "Playwright",
    
    # Tools
    "git": "Git",
    "github": "GitHub",
    "gitlab": "GitLab",
    "jira": "Jira",
    "linux": "Linux",
    "bash": "Bash",
    "shell": "Shell Scripting",
    "vite": "Vite",
    "webpack": "Webpack",
}

# ── Reverse Lookup for Categories ────────────────────────────────────────────

CANONICAL_TO_CATEGORY: Dict[str, str] = {}
for category, skills in CATEGORIZED_SKILLS.items():
    for skill in skills:
        CANONICAL_TO_CATEGORY[skill] = category


def normalize_skill(skill: str) -> str:
    """
    Convert any skill name or alias into its canonical representation.
    Preserves unknown skills in a clean Title Case format.
    """
    if not skill or not skill.strip():
        return ""
    
    cleaned = skill.strip()
    lower = cleaned.lower()
    
    # Direct alias lookup
    if lower in SKILL_ALIASES:
        return SKILL_ALIASES[lower]
    
    # Strip common punctuation wrappers (e.g. quotes, brackets)
    lower_stripped = re.sub(r"^[\s\"'(\[]+|[\s\"')\],.]+$", "", lower)
    if lower_stripped in SKILL_ALIASES:
        return SKILL_ALIASES[lower_stripped]
    
    # Handle acronyms or uppercase terms like "AWS", "SQL", "HTML"
    if cleaned == cleaned.upper() and len(cleaned) <= 5 and cleaned.isalpha():
        return cleaned
    
    # Handle camelCase or already capitalized terms like "PyTorch", "Kubernetes"
    if any(c.isupper() for c in cleaned[1:]):
        return cleaned
    
    # Fallback title case for unknown terms
    words = cleaned.split()
    return " ".join(w.capitalize() for w in words)


def get_skill_category(skill: str) -> str:
    """Return the taxonomic category for a skill."""
    canonical = normalize_skill(skill)
    return CANONICAL_TO_CATEGORY.get(canonical, "Domain / General")


def is_known_skill(skill: str) -> bool:
    """Check if skill exists in canonical registry or alias map."""
    canonical = normalize_skill(skill)
    return canonical in CANONICAL_TO_CATEGORY or skill.lower() in SKILL_ALIASES
