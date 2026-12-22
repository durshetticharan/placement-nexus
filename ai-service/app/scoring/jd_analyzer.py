"""
OPTIO Job Description Analysis Engine
Phase 3A Implementation

Responsibilities:
1. Deconstructs Job Description into structured requirements:
   - Mandatory / Required Skills
   - Preferred / Nice-to-Have Skills
   - Experience Requirements (years, role level)
   - Education Requirements (degree, field)
   - Core Responsibilities
2. Filters out company boilerplate, EEO statements, and hiring fluff.
3. Prevents repeated boilerplate n-grams from contaminating requirement analysis.
"""
from __future__ import annotations

import re
from typing import Dict, List, Optional, Set, Tuple, Any

from app.scoring.taxonomy import normalize_skill, is_known_skill, CATEGORIZED_SKILLS, SKILL_ALIASES

# Boilerplate patterns to exclude from requirements
BOILERPLATE_PATTERNS = [
    re.compile(r"equal opportunity employer|affirmative action|eeo|without regard to race|color|religion|sex|national origin", re.IGNORECASE),
    re.compile(r"competitive salary|health insurance|dental|401\(k\)|vision|pto|paid time off|perks|benefits", re.IGNORECASE),
    re.compile(r"how to apply|submit your resume|apply now|send your application|equal employment", re.IGNORECASE),
    re.compile(r"about (?:us|our company|the company|our team)|who we are|what we do", re.IGNORECASE),
]

REQUIRED_SECTION_HEADERS = [
    "required skills", "requirements", "must have", "must-have", "what you need",
    "minimum qualifications", "basic qualifications", "what you bring", "required qualifications",
    "essential requirements", "core requirements", "required"
]

PREFERRED_SECTION_HEADERS = [
    "preferred skills", "preferred qualifications", "nice to have", "nice-to-have",
    "bonus points", "bonus", "good to have", "plus", "desired skills", "preferred"
]

EXPERIENCE_SECTION_HEADERS = [
    "experience required", "experience", "work experience", "background"
]

EDUCATION_SECTION_HEADERS = [
    "education required", "education", "qualifications", "academic requirements"
]

RESPONSIBILITIES_SECTION_HEADERS = [
    "responsibilities", "duties", "what you will do", "what you'll do", "day to day",
    "role responsibilities", "key responsibilities"
]


class JobDescriptionAnalysis:
    def __init__(
        self,
        raw_text: str = "",
        clean_text: str = "",
        mandatory_skills: Optional[List[str]] = None,
        preferred_skills: Optional[List[str]] = None,
        required_years: Optional[int] = None,
        experience_requirements: Optional[List[str]] = None,
        education_requirements: Optional[List[str]] = None,
        responsibilities: Optional[List[str]] = None,
        all_technical_keywords: Optional[List[str]] = None,
    ):
        self.raw_text = raw_text
        self.clean_text = clean_text
        self.mandatory_skills = mandatory_skills or []
        self.preferred_skills = preferred_skills or []
        self.required_years = required_years
        self.experience_requirements = experience_requirements or []
        self.education_requirements = education_requirements or []
        self.responsibilities = responsibilities or []
        self.all_technical_keywords = all_technical_keywords or []

    def to_dict(self) -> Dict[str, Any]:
        return {
            "mandatorySkills": self.mandatory_skills,
            "preferredSkills": self.preferred_skills,
            "requiredYears": self.required_years,
            "experienceRequirements": self.experience_requirements,
            "educationRequirements": self.education_requirements,
            "responsibilities": self.responsibilities,
            "allKeywords": self.all_technical_keywords,
        }


def remove_boilerplate(text: str) -> str:
    """Remove standard corporate boilerplates and hiring legalese."""
    lines = text.split("\n")
    clean_lines = []
    skip_mode = False

    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
            
        # Check if line initiates boilerplate section
        if any(p.search(stripped) for p in BOILERPLATE_PATTERNS):
            continue

        clean_lines.append(stripped)

    return "\n".join(clean_lines)


def extract_skills_from_text(text: str) -> List[str]:
    """
    Extract technical skills from text using taxonomy vocabulary and alias matching.
    Avoids arbitrary word n-gram extraction.
    """
    found_skills: Set[str] = set()
    lower_text = " " + text.lower() + " "

    # 1. Match against known aliases and canonical terms
    for alias, canonical in SKILL_ALIASES.items():
        pattern = r"(?<![a-zA-Z0-9#+\-.])" + re.escape(alias) + r"(?![a-zA-Z0-9#+\-]|\.(?=[a-zA-Z0-9]))"
        if re.search(pattern, lower_text):
            found_skills.add(canonical)

    # 2. Check canonical list directly
    for category, skills in CATEGORIZED_SKILLS.items():
        for skill in skills:
            pattern = r"(?<![a-zA-Z0-9#+\-.])" + re.escape(skill.lower()) + r"(?![a-zA-Z0-9#+\-]|\.(?=[a-zA-Z0-9]))"
            if re.search(pattern, lower_text):
                found_skills.add(skill)

    return sorted(list(found_skills))


def extract_experience_years(text: str) -> Optional[int]:
    """Extract required minimum years of experience from text."""
    matches = re.findall(r"(\d+)\s*\+?\s*(?:-\s*\d+\s*)?\s*(?:years?|yrs?)(?:\s+of)?(?:\s+experience|\s+work)?", text, re.IGNORECASE)
    if matches:
        try:
            years = [int(m) for m in matches if int(m) <= 25]
            if years:
                return min(years) # Use minimum required
        except Exception:
            pass
    return None


def analyze_job_description(jd_text: str) -> JobDescriptionAnalysis:
    """
    Deconstructs job description into clean, requirement-based data points.
    """
    if not jd_text or not jd_text.strip():
        return JobDescriptionAnalysis()

    clean_jd = remove_boilerplate(jd_text.strip())
    lines = clean_jd.split("\n")

    current_section = "general"
    sections: Dict[str, List[str]] = {
        "required": [],
        "preferred": [],
        "experience": [],
        "education": [],
        "responsibilities": [],
        "general": []
    }

    for line in lines:
        stripped = line.strip()
        lower_line = stripped.lower().rstrip(":")

        # Detect section switches
        if any(h in lower_line for h in REQUIRED_SECTION_HEADERS):
            current_section = "required"
            # Inline content after colon
            if ":" in stripped:
                inline = stripped.split(":", 1)[1].strip()
                if inline:
                    sections["required"].append(inline)
            continue

        if any(h in lower_line for h in PREFERRED_SECTION_HEADERS):
            current_section = "preferred"
            if ":" in stripped:
                inline = stripped.split(":", 1)[1].strip()
                if inline:
                    sections["preferred"].append(inline)
            continue

        if any(h in lower_line for h in EXPERIENCE_SECTION_HEADERS) and len(lower_line) < 35:
            current_section = "experience"
            if ":" in stripped:
                inline = stripped.split(":", 1)[1].strip()
                if inline:
                    sections["experience"].append(inline)
            continue

        if any(h in lower_line for h in EDUCATION_SECTION_HEADERS) and len(lower_line) < 35:
            current_section = "education"
            if ":" in stripped:
                inline = stripped.split(":", 1)[1].strip()
                if inline:
                    sections["education"].append(inline)
            continue

        if any(h in lower_line for h in RESPONSIBILITIES_SECTION_HEADERS) and len(lower_line) < 35:
            current_section = "responsibilities"
            if ":" in stripped:
                inline = stripped.split(":", 1)[1].strip()
                if inline:
                    sections["responsibilities"].append(inline)
            continue

        sections[current_section].append(stripped)

    # 1. Extract Mandatory Skills
    required_text = " ".join(sections["required"])
    mandatory_skills = extract_skills_from_text(required_text)

    # 2. Extract Preferred Skills
    preferred_text = " ".join(sections["preferred"])
    preferred_skills = extract_skills_from_text(preferred_text)
    # Deduplicate: if skill is already mandatory, remove from preferred
    preferred_skills = [s for s in preferred_skills if s not in mandatory_skills]

    # 3. If no explicit section was detected (unstructured JD), extract from entire text
    if not mandatory_skills:
        all_skills = extract_skills_from_text(clean_jd)
        mandatory_skills = all_skills
        preferred_skills = []

    # 4. Experience & Education Extraction
    exp_text = " ".join(sections["experience"])
    if not exp_text:
        # Search whole JD for experience patterns
        exp_matches = re.findall(r".{0,40}\b\d+\s*\+?\s*(?:-\s*\d+\s*)?years?(?:.{0,40})", clean_jd, re.IGNORECASE)
        sections["experience"].extend(exp_matches[:3])
        exp_text = " ".join(sections["experience"])

    required_years = extract_experience_years(exp_text or clean_jd)

    edu_text = " ".join(sections["education"])
    if not edu_text:
        edu_matches = re.findall(r".{0,30}\b(?:bachelor|master|ph\.?d|b\.?tech|b\.?e|computer science|degree)\b.{0,30}", clean_jd, re.IGNORECASE)
        sections["education"].extend(edu_matches[:3])

    # All unique technical keywords
    all_keywords = sorted(list(set(mandatory_skills + preferred_skills)))

    return JobDescriptionAnalysis(
        raw_text=jd_text,
        clean_text=clean_jd,
        mandatory_skills=mandatory_skills,
        preferred_skills=preferred_skills,
        required_years=required_years,
        experience_requirements=sections["experience"],
        education_requirements=sections["education"],
        responsibilities=sections["responsibilities"],
        all_technical_keywords=all_keywords
    )
