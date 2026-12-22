"""
OPTIO Evidence Matching & Semantic Engine
Phase 3B Implementation

Capabilities:
1. Exact normalized skill matching via canonical taxonomy.
2. Technical alias & abbreviation expansion.
3. Sublinear TF-IDF vector cosine similarity on technical vocabulary.
4. Context-aware evidence extraction from Experience & Projects sections.
5. Produces verifiable evidence snippets for each matched requirement.
6. Categorizes match confidence:
   - VERIFIED_WITH_EVIDENCE (present in work experience / projects)
   - MENTIONED_IN_SKILLS (listed in skills section or general text)
   - PARTIAL_SEMANTIC (semantically relevant / related technology)
   - UNVERIFIED_GAP (not found in resume)
"""
from __future__ import annotations

import re
from typing import Dict, List, Optional, Set, Tuple, Any
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app.scoring.taxonomy import normalize_skill, SKILL_ALIASES, CATEGORIZED_SKILLS


class RequirementEvidence:
    def __init__(
        self,
        requirement: str,
        category: str,
        is_mandatory: bool,
        status: str,  # "MATCHED" | "PARTIAL" | "GAP"
        confidence: str,  # "VERIFIED_WITH_EVIDENCE" | "MENTIONED_IN_SKILLS" | "PARTIAL_SEMANTIC" | "UNVERIFIED_GAP"
        evidence_snippet: Optional[str] = None,
        reason: Optional[str] = None,
    ):
        self.requirement = requirement
        self.category = category
        self.is_mandatory = is_mandatory
        self.status = status
        self.confidence = confidence
        self.evidence_snippet = evidence_snippet
        self.reason = reason

    def to_dict(self) -> Dict[str, Any]:
        return {
            "requirement": self.requirement,
            "category": self.category,
            "isMandatory": self.is_mandatory,
            "status": self.status,
            "confidence": self.confidence,
            "evidenceSnippet": self.evidence_snippet,
            "reason": self.reason,
        }


def compute_semantic_similarity(resume_text: str, jd_text: str) -> float:
    """
    Computes TF-IDF vector cosine similarity with sublinear TF scaling
    and technical term n-grams (1, 2) over clean text.
    Returns float from 0.0 to 1.0.
    """
    if not resume_text.strip() or not jd_text.strip():
        return 0.0

    try:
        vectorizer = TfidfVectorizer(
            ngram_range=(1, 2),
            stop_words="english",
            sublinear_tf=True,
            max_features=4000,
            token_pattern=r"(?u)\b[a-zA-Z0-9#+.]{2,}\b"
        )
        matrix = vectorizer.fit_transform([resume_text, jd_text])
        sim = float(cosine_similarity(matrix[0:1], matrix[1:2])[0][0])
        return max(0.0, min(1.0, sim))
    except Exception:
        # Fallback to Jaccard word set similarity
        w1 = set(re.findall(r"\b\w{3,}\b", resume_text.lower()))
        w2 = set(re.findall(r"\b\w{3,}\b", jd_text.lower()))
        if not w1 or not w2:
            return 0.0
        return len(w1 & w2) / len(w1 | w2)


def find_skill_evidence_snippet(skill: str, text: str) -> Optional[str]:
    """
    Finds a sentence or bullet point in text that mentions the skill
    and returns a clean, concise evidence snippet.
    """
    canonical = normalize_skill(skill)
    # Collect all search terms (canonical + aliases)
    search_terms = {canonical.lower()}
    for alias, can in SKILL_ALIASES.items():
        if can.lower() == canonical.lower():
            search_terms.add(alias.lower())

    # Split into lines / sentences
    lines = [l.strip() for l in text.split("\n") if l.strip()]
    for line in lines:
        lower_line = line.lower()
        for term in search_terms:
            pattern = r"(?<![a-zA-Z0-9#+\-.])" + re.escape(term) + r"(?![a-zA-Z0-9#+\-]|\.(?=[a-zA-Z0-9]))"
            if re.search(pattern, lower_line):
                # Clean up bullet markers
                clean_snippet = re.sub(r"^[-*•●]\s*", "", line).strip()
                if len(clean_snippet) > 160:
                    clean_snippet = clean_snippet[:157] + "..."
                return clean_snippet

    return None


def match_requirements(
    resume_sections: Dict[str, str],
    full_resume_text: str,
    mandatory_skills: List[str],
    preferred_skills: List[str],
) -> Tuple[List[RequirementEvidence], List[RequirementEvidence]]:
    """
    Matches mandatory and preferred skills against resume sections with context awareness.
    Returns (mandatory_evidence_list, preferred_evidence_list).
    """
    exp_text = resume_sections.get("experience", "")
    proj_text = resume_sections.get("projects", "")
    skills_text = resume_sections.get("skills", "")
    context_text = f"{exp_text}\n{proj_text}".strip()

    mandatory_results: List[RequirementEvidence] = []
    preferred_results: List[RequirementEvidence] = []

    def evaluate_skill(skill: str, is_mandatory: bool) -> RequirementEvidence:
        canonical = normalize_skill(skill)
        
        # Check in experience & projects first (highest confidence)
        exp_snippet = find_skill_evidence_snippet(canonical, context_text)
        if exp_snippet:
            return RequirementEvidence(
                requirement=canonical,
                category="Technical Skill",
                is_mandatory=is_mandatory,
                status="MATCHED",
                confidence="VERIFIED_WITH_EVIDENCE",
                evidence_snippet=exp_snippet,
                reason=None
            )

        # Check in Skills section
        skills_snippet = find_skill_evidence_snippet(canonical, skills_text)
        if skills_snippet:
            return RequirementEvidence(
                requirement=canonical,
                category="Technical Skill",
                is_mandatory=is_mandatory,
                status="MATCHED",
                confidence="MENTIONED_IN_SKILLS",
                evidence_snippet=skills_snippet,
                reason="Listed in Skills section without detailed work experience bullet."
            )

        # Check in entire resume text
        general_snippet = find_skill_evidence_snippet(canonical, full_resume_text)
        if general_snippet:
            return RequirementEvidence(
                requirement=canonical,
                category="Technical Skill",
                is_mandatory=is_mandatory,
                status="MATCHED",
                confidence="MENTIONED_IN_SKILLS",
                evidence_snippet=general_snippet,
                reason="Mentioned in resume profile."
            )

        # Not found
        return RequirementEvidence(
            requirement=canonical,
            category="Technical Skill",
            is_mandatory=is_mandatory,
            status="GAP",
            confidence="UNVERIFIED_GAP",
            evidence_snippet=None,
            reason="Not found in uploaded resume text."
        )

    for skill in mandatory_skills:
        mandatory_results.append(evaluate_skill(skill, is_mandatory=True))

    for skill in preferred_skills:
        preferred_results.append(evaluate_skill(skill, is_mandatory=False))

    return mandatory_results, preferred_results
