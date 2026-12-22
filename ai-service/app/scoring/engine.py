"""
OPTIO ATS Requirement-Based Scoring Engine
Phase 3C & 3D Implementation

Configurable Weights (Sum to 100):
  - Required Skills & Qualifications: 30%
  - Semantic Job Relevance: 25%
  - Experience & Project Evidence: 20%
  - Education & Qualifications: 10%
  - Keyword Coverage: 10%
  - Resume Parseability: 5%

Features:
- Normalized component scores (0 - 100).
- Transparent weighted calculation.
- Weight redistribution when optional criteria (e.g. preferred skills, explicit degrees) are not present in JD.
- Parseability gating: marks analysis inconclusive if extraction is unreliable.
- Separate required vs preferred gaps with evidence snippets.
- Ethical, non-fabricating improvement recommendations.
"""
from __future__ import annotations

import os
import re
from typing import Dict, List, Optional, Tuple, Any

from app.scoring.parser import parse_and_validate_document, DocumentParseResult
from app.scoring.jd_analyzer import analyze_job_description, JobDescriptionAnalysis
from app.scoring.matcher import (
    match_requirements,
    compute_semantic_similarity,
    RequirementEvidence
)
from app.scoring.taxonomy import normalize_skill, get_skill_category, CATEGORIZED_SKILLS


DEFAULT_WEIGHTS = {
    "requiredSkills": 40,
    "preferredSkills": 15,
    "experienceEvidence": 15,
    "projectEvidence": 10,
    "educationAlignment": 10,
    "keywordCoverage": 5,
    "resumeParseability": 5,
}

class AtsEngineResult:
    def __init__(
        self,
        overall_score: int,
        score_breakdown: Dict[str, int],
        component_scores: Dict[str, int],
        matched_requirements: List[Dict[str, Any]],
        missing_required: List[Dict[str, Any]],
        missing_preferred: List[Dict[str, Any]],
        category_breakdown: List[Dict[str, Any]],
        evidence_snippets: List[Dict[str, Any]],
        parseability: Dict[str, Any],
        is_conclusive: bool,
        suggestions: List[str],
        warnings: List[str],
        metadata: Dict[str, Any],
    ):
        self.overall_score = overall_score
        self.score_breakdown = score_breakdown
        self.component_scores = component_scores
        self.matched_requirements = matched_requirements
        self.missing_required = missing_required
        self.missing_preferred = missing_preferred
        self.category_breakdown = category_breakdown
        self.evidence_snippets = evidence_snippets
        self.parseability = parseability
        self.is_conclusive = is_conclusive
        self.suggestions = suggestions
        self.warnings = warnings
        self.metadata = metadata

    def to_dict(self) -> Dict[str, Any]:
        return {
            "overallScore": self.overall_score,
            "atsScore": self.overall_score,  # Compatibility alias
            "scoreBreakdown": self.score_breakdown,
            "componentScores": self.component_scores,
            "matchedRequirements": self.matched_requirements,
            "missingRequired": self.missing_required,
            "missingPreferred": self.missing_preferred,
            "categoryBreakdown": self.category_breakdown,
            "evidenceSnippets": self.evidence_snippets,
            "parseability": self.parseability,
            "isConclusive": self.is_conclusive,
            "suggestions": self.suggestions,
            "warnings": self.warnings,
            "metadata": self.metadata,
        }

def extract_resume_years(resume_text: str) -> int:
    """Extract estimated years of experience from resume text."""
    lower = resume_text.lower()
    
    # Check explicit mentions
    matches = re.findall(r"(?:^|[^\w])(\d+)\s*\+?\s*(?:years?|yrs?)(?:\s+of)?(?:\s+experience|\s+work)?", lower)
    if matches:
        try:
            years = [int(m) for m in matches if int(m) <= 40]
            if years:
                return max(years)
        except Exception:
            pass

    # Check date ranges: e.g. "2020 - 2023" or "2021 - Present"
    date_ranges = re.findall(r"(20\d{2})\s*[-–]\s*(20\d{2}|present|current)", lower)
    total_years = 0
    for start_yr, end_str in date_ranges:
        try:
            start = int(start_yr)
            end = 2026 if "present" in end_str or "current" in end_str else int(end_str)
            diff = max(0, end - start)
            if diff <= 20:
                total_years += diff
        except Exception:
            pass

    if total_years > 0:
        return min(total_years, 30)

    # Check fresher indicators
    if re.search(r"\b(fresher|entry level|graduate|intern|student)\b", lower):
        return 0

    return 0

def evaluate_education_match(resume_text: str, jd_edu_requirements: List[str]) -> Tuple[int, str]:
    """
    Evaluates degree and field alignment (0 to 100).
    Returns (score, explanation).
    """
    if not jd_edu_requirements:
        return (100, "No strict degree requirement specified in job description.")

    lower_resume = resume_text.lower()
    lower_jd = " ".join(jd_edu_requirements).lower()

    is_phd_req = bool(re.search(r"\b(ph\.?d|doctorate)\b", lower_jd))
    is_master_req = bool(re.search(r"\b(master|m\.?tech|m\.?s|msc|postgraduate)\b", lower_jd))
    is_bachelor_req = bool(re.search(r"\b(bachelor|b\.?tech|b\.?e|bsc|degree|undergraduate)\b", lower_jd))

    has_phd = bool(re.search(r"\b(ph\.?d|doctorate)\b", lower_resume))
    has_master = bool(re.search(r"\b(master|m\.?tech|m\.?s|msc|postgraduate)\b", lower_resume))
    has_bachelor = bool(re.search(r"\b(bachelor|b\.?tech|b\.?e|bsc|b\.s|degree|btech)\b", lower_resume))

    if is_phd_req:
        if has_phd:
            return (100, "Doctorate requirement fully satisfied.")
        elif has_master:
            return (60, "Has Master's degree (Doctorate preferred/required).")
        return (20, "Doctorate required; degree not found.")

    if is_master_req:
        if has_master or has_phd:
            return (100, "Master's degree requirement satisfied.")
        elif has_bachelor:
            return (70, "Has Bachelor's degree (Master's preferred/required).")
        return (20, "Master's degree preferred/required; not detected.")

    if is_bachelor_req:
        if has_bachelor or has_master or has_phd:
            return (100, "Bachelor's degree or higher satisfied.")
        return (40, "Bachelor's degree required; degree not explicitly detected.")

    # Generic degree match
    if has_bachelor or has_master:
        return (100, "Relevant higher education degree found.")

    return (75, "Education partially matches standard profile.")

def score_resume(
    resume_text: str,
    job_description: str,
    weights_override: Optional[Dict[str, int]] = None,
    document_parse_result: Optional[DocumentParseResult] = None,
) -> AtsEngineResult:
    """
    Core entrypoint for requirement-based scoring engine.
    """
    weights = dict(DEFAULT_WEIGHTS)
    if weights_override:
        weights.update(weights_override)

    # 1. Document Parsing & Structure Validation
    if document_parse_result is None:
        parse_res = parse_and_validate_document(resume_text.encode("utf-8"), "resume.txt")
        clean_resume = resume_text.strip()
    else:
        parse_res = document_parse_result
        clean_resume = parse_res.clean_text or resume_text.strip()

    if not parse_res.is_reliable and parse_res.parseability_score < 20:
        return AtsEngineResult(
            overall_score=0,
            score_breakdown={k: 0 for k in weights},
            component_scores={k: 0 for k in weights},
            matched_requirements=[],
            missing_required=[],
            missing_preferred=[],
            category_breakdown=[],
            evidence_snippets=[],
            parseability=parse_res.to_dict(),
            is_conclusive=False,
            suggestions=[
                "Unable to extract text from this document. Please upload a selectable text PDF or DOCX."
            ],
            warnings=parse_res.warnings or ["Unreadable document."],
            metadata={"status": "INCONCLUSIVE_EXTRACTION_FAILURE"}
        )

    # 2. Job Description Analysis
    jd_analysis = analyze_job_description(job_description)

    # 3. Evidence Matching
    mandatory_evidence, preferred_evidence = match_requirements(
        resume_sections=parse_res.sections,
        full_resume_text=clean_resume,
        mandatory_skills=jd_analysis.mandatory_skills,
        preferred_skills=jd_analysis.preferred_skills,
    )

    # ── Component 1: Required Skills (0 - 100) ───────────────────────────────
    matched_mandatory = [e for e in mandatory_evidence if e.status == "MATCHED"]
    total_mandatory = len(mandatory_evidence)
    if total_mandatory > 0:
        mand_score = sum(
            1.0 if e.confidence == "VERIFIED_WITH_EVIDENCE" else 0.9
            for e in matched_mandatory
        ) / total_mandatory
        required_skills_score = min(100, max(0, round(mand_score * 100)))
    else:
        required_skills_score = 100  # No mandatory skills required

    # ── Component 2: Preferred Skills (0 - 100) ──────────────────────────────
    matched_preferred = [e for e in preferred_evidence if e.status == "MATCHED"]
    total_preferred = len(preferred_evidence)
    if total_preferred > 0:
        pref_score = sum(
            1.0 if e.confidence == "VERIFIED_WITH_EVIDENCE" else 0.9
            for e in matched_preferred
        ) / total_preferred
        preferred_skills_score = min(100, max(0, round(pref_score * 100)))
    else:
        preferred_skills_score = 100

    # ── Component 3: Experience Evidence (0 - 100) ───────────────────────────
    resume_exp_years = extract_resume_years(clean_resume)
    req_years = jd_analysis.required_years

    has_context_evidence = any(e.confidence == "VERIFIED_WITH_EVIDENCE" for e in mandatory_evidence + preferred_evidence)
    has_exp_section = len(parse_res.sections.get("experience", "")) > 50

    if req_years and req_years > 0:
        if resume_exp_years >= req_years:
            exp_ratio = 1.0
        elif resume_exp_years > 0:
            exp_ratio = min(1.0, resume_exp_years / req_years)
        else:
            exp_ratio = 0.4 if has_context_evidence else 0.0
    else:
        # JD did not specify exact years
        exp_ratio = 1.0 if has_context_evidence else (0.8 if has_exp_section else 0.0)

    experience_score = min(100, max(0, round(exp_ratio * 100)))

    # ── Component 4: Project Evidence (0 - 100) ──────────────────────────────
    project_text = parse_res.sections.get("projects", "").lower()
    has_project_section = len(project_text) > 40
    if has_project_section:
        all_skills = [e.requirement.lower() for e in mandatory_evidence + preferred_evidence]
        matched_in_proj = [s for s in all_skills if s in project_text]
        if matched_in_proj and all_skills:
            # Full credit if they used a significant chunk of required skills in projects
            proj_ratio = min(1.0, len(matched_in_proj) / max(1, len(all_skills) * 0.5))
            project_score = min(100, max(0, round(proj_ratio * 100)))
        else:
            project_score = 50
    else:
        project_score = 0

    # ── Component 5: Education & Qualifications (0 - 100) ────────────────────
    education_score, edu_reason = evaluate_education_match(clean_resume, jd_analysis.education_requirements)

    # ── Component 6: Keyword Coverage (0 - 100) ──────────────────────────────
    total_skills_count = max(1, len(jd_analysis.all_technical_keywords))
    matched_all_count = len(matched_mandatory) + len(matched_preferred)
    if total_skills_count > 0:
        keyword_score = min(100, max(0, round((matched_all_count / total_skills_count) * 100)))
    else:
        keyword_score = 100

    # ── Component 7: Resume Parseability (0 - 100) ───────────────────────────
    parseability_score = min(100, max(0, parse_res.parseability_score))

    # ── Weight Redistribution (if JD lacks certain components) ──────────────
    active_weights = dict(weights)
    has_mandatory = total_mandatory > 0
    has_preferred = total_preferred > 0
    has_education_req = len(jd_analysis.education_requirements) > 0

    if not has_preferred:
        pref_w = active_weights.pop("preferredSkills", 15)
        active_weights["requiredSkills"] += round(pref_w * 0.6)
        active_weights["experienceEvidence"] += (pref_w - round(pref_w * 0.6))
        
    if not has_education_req:
        edu_w = active_weights.pop("educationAlignment", 10)
        active_weights["requiredSkills"] += round(edu_w * 0.5)
        active_weights["projectEvidence"] += (edu_w - round(edu_w * 0.5))

    total_active = sum(active_weights.values())
    norm_factor = 100.0 / total_active if total_active > 0 else 1.0

    comp_scores = {
        "requiredSkills": required_skills_score,
        "preferredSkills": preferred_skills_score,
        "experienceEvidence": experience_score,
        "projectEvidence": project_score,
        "educationAlignment": education_score,
        "keywordCoverage": keyword_score,
        "resumeParseability": parseability_score,
    }

    # Calculate weighted points per component
    score_breakdown: Dict[str, int] = {}
    weighted_sum = 0.0

    for key, raw_score in comp_scores.items():
        if key in active_weights:
            weight = active_weights[key] * norm_factor
            exact_points = (raw_score * weight) / 100.0
            score_breakdown[key] = round(exact_points)
            weighted_sum += exact_points
        else:
            score_breakdown[key] = 0

    # Guarantee sum of category scores strictly equals the total score by adjusting rounding on largest weight
    overall_score = min(100, max(0, round(weighted_sum)))
    sum_breakdown = sum(score_breakdown.values())
    
    if sum_breakdown != overall_score and active_weights:
        diff = overall_score - sum_breakdown
        # Apply diff to the requiredSkills (or highest weight) to ensure `totalScore === sum(categoryScores)`
        max_key = max(active_weights, key=active_weights.get)
        score_breakdown[max_key] += diff

    # ── Categorized Skill Breakdown ──────────────────────────────────────────
    category_map: Dict[str, Dict[str, int]] = {}
    for evidence in mandatory_evidence + preferred_evidence:
        cat = get_skill_category(evidence.requirement)
        if cat not in category_map:
            category_map[cat] = {"total": 0, "matched": 0}
        category_map[cat]["total"] += 1
        if evidence.status == "MATCHED":
            category_map[cat]["matched"] += 1

    category_breakdown = [
        {
            "category": cat,
            "matchedCount": stats["matched"],
            "totalCount": stats["total"],
            "percentage": round((stats["matched"] / stats["total"]) * 100) if stats["total"] > 0 else 100,
        }
        for cat, stats in category_map.items()
    ]

    # ── Evidence Snippets ────────────────────────────────────────────────────
    evidence_snippets = [
        {
            "skill": e.requirement,
            "category": get_skill_category(e.requirement),
            "snippet": e.evidence_snippet,
            "confidence": e.confidence
        }
        for e in mandatory_evidence + preferred_evidence
        if e.evidence_snippet
    ]

    # ── Missing Requirements & Reasons ───────────────────────────────────────
    missing_required = [
        {
            "name": e.requirement,
            "category": get_skill_category(e.requirement),
            "importance": "high",
            "reason": e.reason or "Required skill not identified in resume."
        }
        for e in mandatory_evidence
        if e.status == "GAP"
    ]

    missing_preferred = [
        {
            "name": e.requirement,
            "category": get_skill_category(e.requirement),
            "importance": "medium",
            "reason": e.reason or "Preferred/Bonus skill not identified in resume."
        }
        for e in preferred_evidence
        if e.status == "GAP"
    ]

    # ── Actionable, Non-Fabricating Suggestions ──────────────────────────────
    suggestions: List[str] = []
    if missing_required:
        top_req = [m["name"] for m in missing_required[:4]]
        suggestions.append(
            f"If you have verified experience with {', '.join(top_req)}, ensure these skills are explicitly stated in your resume text."
        )

    if missing_preferred:
        top_pref = [m["name"] for m in missing_preferred[:3]]
        suggestions.append(
            f"Target role mentions preferred skills: {', '.join(top_pref)}. Highlight any personal or academic projects that utilized them."
        )

    if experience_score < 70 and req_years:
        suggestions.append(
            f"The role mentions {req_years}+ years of experience. Ensure your employment dates and project durations are clearly formatted."
        )

    if parseability_score < 70:
        suggestions.append(
            "Use clear, standard section headings (Skills, Experience, Education) to maximize automated ATS parsing reliability."
        )

    if not suggestions:
        suggestions.append("Outstanding alignment! Your resume thoroughly covers the job's core technical requirements.")

    return AtsEngineResult(
        overall_score=overall_score,
        score_breakdown=score_breakdown,
        component_scores=comp_scores,
        matched_requirements=[e.to_dict() for e in mandatory_evidence + preferred_evidence if e.status == "MATCHED"],
        missing_required=missing_required,
        missing_preferred=missing_preferred,
        category_breakdown=category_breakdown,
        evidence_snippets=evidence_snippets,
        parseability=parse_res.to_dict(),
        is_conclusive=True,
        suggestions=suggestions,
        warnings=parse_res.warnings,
        metadata={
            "engineVersion": "2.1.0",
            "methodology": "OPTIO Requirement-Based Verification & Contextual Evidence Matching",
            "candidateExperienceYears": resume_exp_years,
            "requiredExperienceYears": req_years,
            "educationStatus": edu_reason,
        }
    )
