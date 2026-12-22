"""
Pydantic schemas for all AI API endpoints (request + response).
All schemas enforce strict types — FastAPI/Pydantic rejects invalid AI output.
"""
from __future__ import annotations

from typing import Any, Optional
from pydantic import BaseModel, Field


# ── Request schemas ────────────────────────────────────────────────────────────

class ResumeAnalysisRequest(BaseModel):
    resume_text: str = Field(..., max_length=50_000, description="Extracted plain-text content of the resume")
    student_id: str = Field(..., description="Student ID (used for context, not stored in prompt)")
    job_description: Optional[str] = Field(None, max_length=10_000, description="Optional target job description to analyze against")


class CareerGuidanceRequest(BaseModel):
    student_id: str
    current_skills: list[str] = Field(default_factory=list)
    career_goal: Optional[str] = None
    skill_gaps: list[str] = Field(default_factory=list)
    readiness_score: Optional[int] = Field(None, ge=0, le=100)
    cgpa: Optional[float] = None
    graduation_year: Optional[int] = None
    placement_status: Optional[str] = None


class InterviewQuestionsRequest(BaseModel):
    role: str = Field(..., max_length=200)
    required_skills: list[str] = Field(default_factory=list)
    interview_type: str = Field(default="General", description="Technical|Behavioral|HR|Mixed")
    count: int = Field(default=5, ge=1, le=10)
    drive_context: Optional[str] = Field(None, max_length=1000)


class InterviewEvaluateRequest(BaseModel):
    question: str = Field(..., max_length=1000)
    answer: str = Field(..., max_length=5000)
    role: str = Field(..., max_length=200)
    topic: Optional[str] = None


class DrivePreparationRequest(BaseModel):
    student_id: str
    drive_role: str = Field(..., max_length=200)
    drive_description: Optional[str] = Field(None, max_length=2000)
    required_skills: list[str] = Field(default_factory=list)
    preferred_skills: list[str] = Field(default_factory=list)
    student_skills: list[str] = Field(default_factory=list)
    skill_gaps: list[str] = Field(default_factory=list)
    readiness_score: Optional[int] = Field(None, ge=0, le=100)
    preparation_progress: Optional[int] = Field(None, ge=0, le=100, description="Percent of preparation tasks completed")


# ── Response schemas ────────────────────────────────────────────────────────────

class ResumeAnalysisResponse(BaseModel):
    summary: str
    ats_score: Optional[int] = Field(None, alias="atsScore", ge=0, le=100)
    extracted_skills: list[str] = Field(default_factory=list, alias="extractedSkills")
    missing_sections: list[str] = Field(default_factory=list, alias="missingSections")
    strengths: list[str] = Field(default_factory=list)
    improvements: list[str] = Field(default_factory=list)
    keyword_density: Optional[dict[str, Any]] = Field(None, alias="keywordDensity")
    jd_required_skills: list[str] = Field(default_factory=list, alias="jdRequiredSkills")
    jd_preferred_skills: list[str] = Field(default_factory=list, alias="jdPreferredSkills")
    jd_keywords: list[str] = Field(default_factory=list, alias="jdKeywords")
    resume_keywords: list[str] = Field(default_factory=list, alias="resumeKeywords")
    resume_experience: list[Any] = Field(default_factory=list, alias="resumeExperience")
    resume_projects: list[Any] = Field(default_factory=list, alias="resumeProjects")
    resume_education: list[Any] = Field(default_factory=list, alias="resumeEducation")
    resume_sections: list[str] = Field(default_factory=list, alias="resumeSections")
    jd_experience_requirements: list[str] = Field(default_factory=list, alias="jdExperienceRequirements")
    jd_education_requirements: list[str] = Field(default_factory=list, alias="jdEducationRequirements")
    vector_similarity: Optional[float] = Field(None, alias="vectorSimilarity")
    keyword_match_score: Optional[float] = Field(None, alias="keywordMatchScore")
    category_breakdown: Optional[list[dict[str, Any]]] = Field(None, alias="categoryBreakdown")
    missing_keywords_details: Optional[list[dict[str, Any]]] = Field(None, alias="missingKeywordsDetails")
    confidence: str = "LOW"
    is_ai_generated: bool = Field(True, alias="isAiGenerated")
    prompt_version: str = Field("1.0", alias="promptVersion")
    model: Optional[str] = None

    class Config:
        populate_by_name = True


class ResumeMatchRequest(BaseModel):
    resume_text: str = Field(..., max_length=50_000, description="Extracted plain-text resume content")
    job_description: str = Field(..., max_length=20_000, description="Target job description")
    student_id: Optional[str] = Field(None, description="Optional student identifier")


class CategoryScore(BaseModel):
    category: str
    matchedCount: int
    totalCount: int
    percentage: int


class ResumeMatchResponse(BaseModel):
    match_percentage: int = Field(..., alias="matchPercentage")
    vector_similarity: int = Field(..., alias="vectorSimilarity")
    keyword_match_score: int = Field(..., alias="keywordMatchScore")
    experience_relevance_score: int = Field(..., alias="experienceRelevanceScore")
    project_relevance_score: int = Field(..., alias="projectRelevanceScore")
    matched_keywords_count: int = Field(..., alias="matchedKeywordsCount")
    total_jd_keywords_count: int = Field(..., alias="totalJdKeywordsCount")
    matched_keywords: list[str] = Field(default_factory=list, alias="matchedKeywords")
    missing_keywords: list[str] = Field(default_factory=list, alias="missingKeywords")
    missing_keywords_details: list[dict[str, Any]] = Field(default_factory=list, alias="missingKeywordsDetails")
    category_breakdown: list[CategoryScore] = Field(default_factory=list, alias="categoryBreakdown")
    suggestions: list[str] = Field(default_factory=list)
    methodology: str = "Resume-Matcher Vector Embedding (TF-IDF) + N-Gram Skill Taxonomy Gap Analysis"
    is_ai_generated: bool = Field(True, alias="isAiGenerated")

    class Config:
        populate_by_name = True


class CareerGuidanceResponse(BaseModel):
    summary: str
    strengths: list[str] = Field(default_factory=list)
    gaps: list[str] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)
    short_term_actions: list[str] = Field(default_factory=list, alias="shortTermActions")
    long_term_actions: list[str] = Field(default_factory=list, alias="longTermActions")
    confidence: str = "LOW"
    is_ai_generated: bool = Field(True, alias="isAiGenerated")
    prompt_version: str = Field("1.0", alias="promptVersion")

    class Config:
        populate_by_name = True


class InterviewQuestion(BaseModel):
    id: int
    question: str
    topic: str
    difficulty: str
    hint: Optional[str] = None


class InterviewQuestionsResponse(BaseModel):
    questions: list[InterviewQuestion]
    is_ai_generated: bool = Field(True, alias="isAiGenerated")
    prompt_version: str = Field("1.0", alias="promptVersion")

    class Config:
        populate_by_name = True


class EvaluationDetail(BaseModel):
    relevance: int = Field(..., ge=1, le=10)
    clarity: int = Field(..., ge=1, le=10)
    technical_depth: int = Field(..., ge=1, le=10, alias="technicalDepth")
    completeness: int = Field(..., ge=1, le=10)
    overall: int = Field(..., ge=1, le=10)
    feedback: str
    improvements: list[str] = Field(default_factory=list)
    strengths: list[str] = Field(default_factory=list)

    class Config:
        populate_by_name = True


class InterviewEvaluateResponse(BaseModel):
    evaluation: EvaluationDetail
    is_ai_generated: bool = Field(True, alias="isAiGenerated")
    prompt_version: str = Field("1.0", alias="promptVersion")

    class Config:
        populate_by_name = True


class DrivePreparationResponse(BaseModel):
    summary: str
    readiness_assessment: str = Field("NEEDS_WORK", alias="readinessAssessment")
    priorities: list[str] = Field(default_factory=list)
    suggested_topics: list[str] = Field(default_factory=list, alias="suggestedTopics")
    interview_focus: list[str] = Field(default_factory=list, alias="interviewFocus")
    timeline_advice: Optional[str] = Field(None, alias="timelineAdvice")
    is_ai_generated: bool = Field(True, alias="isAiGenerated")
    prompt_version: str = Field("1.0", alias="promptVersion")

    class Config:
        populate_by_name = True


class ErrorResponse(BaseModel):
    error: str
    code: str
    detail: Optional[str] = None


# ── OPTIO Requirement-Based Scoring Schemas ───────────────────────────────────

class OptioScoreRequest(BaseModel):
    resume_text: str = Field(..., max_length=60_000, description="Extracted resume text content")
    job_description: str = Field(..., max_length=25_000, description="Job description text")
    student_id: Optional[str] = Field(None, description="Optional student identifier")
    weights_override: Optional[dict[str, int]] = Field(None, description="Optional custom weights")
    filename: Optional[str] = Field("resume.pdf", description="Original file name if available")


class OptioScoreResponse(BaseModel):
    overallScore: int = Field(..., ge=0, le=100)
    atsScore: int = Field(..., ge=0, le=100)
    scoreBreakdown: dict[str, int]
    componentScores: dict[str, int]
    matchedRequirements: list[dict[str, Any]] = Field(default_factory=list)
    missingRequired: list[dict[str, Any]] = Field(default_factory=list)
    missingPreferred: list[dict[str, Any]] = Field(default_factory=list)
    categoryBreakdown: list[dict[str, Any]] = Field(default_factory=list)
    evidenceSnippets: list[dict[str, Any]] = Field(default_factory=list)
    parseability: dict[str, Any] = Field(default_factory=dict)
    isConclusive: bool = True
    suggestions: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
    methodology: str = "OPTIO Requirement-Based Verification & Contextual Evidence Matching"
    version: str = "2.1.0"
    isAiGenerated: bool = False

    class Config:
        populate_by_name = True
