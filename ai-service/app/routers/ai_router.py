"""
AI API routers.
All endpoints require the internal service key (X-Internal-Key header).
The key is set via AI_INTERNAL_KEY environment variable — never exposed to the frontend.
"""
from __future__ import annotations

import os
from fastapi import APIRouter, Depends, HTTPException, Header, UploadFile, File, Form
from fastapi.responses import JSONResponse
from typing import Optional
import logging

logger = logging.getLogger(__name__)

from app.schemas import (
    ResumeAnalysisRequest,
    ResumeAnalysisResponse,
    ResumeMatchRequest,
    ResumeMatchResponse,
    OptioScoreRequest,
    OptioScoreResponse,
    CareerGuidanceRequest,
    CareerGuidanceResponse,
    InterviewQuestionsRequest,
    InterviewQuestionsResponse,
    InterviewEvaluateRequest,
    InterviewEvaluateResponse,
    DrivePreparationRequest,
    DrivePreparationResponse,
)
from app.services.ai_service import (
    analyze_resume,
    career_guidance,
    generate_interview_questions,
    evaluate_interview_answer,
    drive_preparation_advice,
)
from app.services.resume_matcher import match_resume_to_jd
from app.scoring.engine import score_resume
from app.scoring.parser import parse_and_validate_document
from app.utils.pdf import extract_text_from_pdf, truncate_text

router = APIRouter(prefix="/ai", tags=["AI"])


# ── Internal Auth ──────────────────────────────────────────────────────────────

def verify_internal_key(x_internal_key: str = Header(...)):
    """Validate the service-to-service key. Never exposed to frontend."""
    expected = os.environ.get("AI_INTERNAL_KEY", "")
    if not expected:
        # In development with AI_INTERNAL_KEY unset, allow localhost calls
        # (controlled by NODE_ENV=development on the caller)
        return
    if x_internal_key != expected:
        raise HTTPException(status_code=403, detail="Invalid internal service key.")


# ── OPTIO Requirement-Based Scoring Engine ─────────────────────────────────────

@router.post("/ats/score", response_model=OptioScoreResponse)
async def ats_score(
    payload: OptioScoreRequest,
    _=Depends(verify_internal_key),
):
    """
    OPTIO ATS Requirement-Based Verification & Scoring Engine (Version 2.1.0).
    - Structured JD requirement deconstruction (mandatory vs preferred)
    - Normalization via versioned skill taxonomy & technical aliases
    - Context-aware experience and project evidence matching with verified snippets
    - 6-Pillar Configurable Scoring (30% Req / 25% Sem / 20% Exp / 10% Edu / 10% Kw / 5% Parse)
    - Ethical suggestions (no skill fabrication)
    """
    if len(payload.resume_text.strip()) < 25:
        raise HTTPException(status_code=400, detail="Resume text too short to score.")
    if len(payload.job_description.strip()) < 15:
        raise HTTPException(status_code=400, detail="Job description too short to score.")

    try:
        score_res = score_resume(
            resume_text=payload.resume_text,
            job_description=payload.job_description,
            weights_override=payload.weights_override,
        )
        return OptioScoreResponse(
            overallScore=score_res.overall_score,
            atsScore=score_res.overall_score,
            scoreBreakdown=score_res.score_breakdown,
            componentScores=score_res.component_scores,
            matchedRequirements=score_res.matched_requirements,
            missingRequired=score_res.missing_required,
            missingPreferred=score_res.missing_preferred,
            categoryBreakdown=score_res.category_breakdown,
            evidenceSnippets=score_res.evidence_snippets,
            parseability=score_res.parseability,
            isConclusive=score_res.is_conclusive,
            suggestions=score_res.suggestions,
            warnings=score_res.warnings,
            metadata=score_res.metadata,
            methodology="OPTIO Requirement-Based Verification & Contextual Evidence Matching",
            version="2.1.0",
            isAiGenerated=False,
        )
    except Exception as exc:
        logger.error(f"Error in ats_score: {exc}")
        raise HTTPException(status_code=500, detail=f"ATS scoring failed: {exc}")


@router.post("/resume/match", response_model=ResumeMatchResponse)
async def resume_match(
    payload: ResumeMatchRequest,
    _=Depends(verify_internal_key),
):
    """
    Perform deep Resume-to-JD vector matching & gap analysis.
    Powered by the OPTIO Requirement-Based Verification & Semantic Engine.
    """
    if len(payload.resume_text.strip()) < 25:
        raise HTTPException(status_code=400, detail="Resume text too short to match.")
    if len(payload.job_description.strip()) < 15:
        raise HTTPException(status_code=400, detail="Job description too short to match.")

    try:
        score_res = score_resume(
            resume_text=payload.resume_text,
            job_description=payload.job_description,
        )
        
        matched_kw = [m["requirement"] for m in score_res.matched_requirements]
        missing_kw = [m["name"] for m in score_res.missing_required]
        missing_details = score_res.missing_required + score_res.missing_preferred

        return ResumeMatchResponse(
            matchPercentage=score_res.overall_score,
            vectorSimilarity=score_res.component_scores.get("semanticRelevance", 0),
            keywordMatchScore=score_res.component_scores.get("keywordCoverage", 0),
            experienceRelevanceScore=score_res.component_scores.get("experienceEvidence", 0),
            projectRelevanceScore=score_res.component_scores.get("experienceEvidence", 0),
            matchedKeywordsCount=len(matched_kw),
            totalJdKeywordsCount=len(matched_kw) + len(missing_kw),
            matchedKeywords=matched_kw,
            missingKeywords=missing_kw,
            missingKeywordsDetails=missing_details,
            categoryBreakdown=score_res.category_breakdown,
            suggestions=score_res.suggestions,
            methodology="OPTIO Requirement-Based Verification & Contextual Evidence Matching",
            isAiGenerated=False,
        )
    except Exception as exc:
        logger.error(f"Error in resume_match: {exc}")
        raise HTTPException(status_code=500, detail=f"Resume matching failed: {exc}")


@router.post("/resume/analyze", response_model=ResumeAnalysisResponse)
async def resume_analyze(
    payload: ResumeAnalysisRequest,
    _=Depends(verify_internal_key),
):
    """
    Analyze resume text with AI and vector semantics.
    Text must already be extracted by the Node backend.
    AI output is advisory; does not alter any profile data automatically.
    """
    if len(payload.resume_text.strip()) < 50:
        raise HTTPException(status_code=400, detail="Resume text too short to analyze.")
    safe_text = truncate_text(payload.resume_text, max_chars=20_000)
    try:
        result = await analyze_resume(safe_text, payload.job_description)
        return ResumeAnalysisResponse(
            summary=result.get("summary", "No summary available."),
            atsScore=result.get("atsScore") or result.get("ats_score"),
            extractedSkills=result.get("extractedSkills", result.get("extracted_skills", [])),
            missingSections=result.get("missingSections", result.get("missing_sections", [])),
            strengths=result.get("strengths", []),
            improvements=result.get("improvements", []),
            keywordDensity=result.get("keywordDensity"),
            jdRequiredSkills=result.get("jdRequiredSkills", []),
            jdPreferredSkills=result.get("jdPreferredSkills", []),
            jdKeywords=result.get("jdKeywords", []),
            resumeKeywords=result.get("resumeKeywords", []),
            resumeExperience=result.get("resumeExperience", []),
            resumeProjects=result.get("resumeProjects", []),
            resumeEducation=result.get("resumeEducation", []),
            resumeSections=result.get("resumeSections", []),
            jdExperienceRequirements=result.get("jdExperienceRequirements", []),
            jdEducationRequirements=result.get("jdEducationRequirements", []),
            vectorSimilarity=result.get("vectorSimilarity"),
            keywordMatchScore=result.get("keywordMatchScore"),
            categoryBreakdown=result.get("categoryBreakdown"),
            missingKeywordsDetails=result.get("missingKeywordsDetails"),
            confidence=result.get("confidence", "LOW"),
            isAiGenerated=True,
            promptVersion=result.get("promptVersion", "1.0"),
            model=result.get("model"),
        )
    except ValueError as exc:
        raise HTTPException(status_code=502, detail=f"AI returned invalid output: {exc}")
    except Exception as exc:
        logger.error(f"AI service error in resume_analyze: {exc}")
        raise HTTPException(status_code=503, detail="AI service temporarily unavailable. Please try again.")


# ── Resume PDF / DOCX Upload (extraction endpoint) ───────────────────────────

@router.post("/resume/extract-text")
async def resume_extract_text(
    file: UploadFile = File(...),
    _=Depends(verify_internal_key),
):
    """
    Accept a PDF or DOCX file and return its extracted plain text.
    Validates parseability, section headers, and returns warnings for scanned documents.
    """
    filename = file.filename or "resume.pdf"
    content = await file.read()
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Document exceeds 10 MB limit.")

    parse_result = parse_and_validate_document(content, filename=filename)

    if not parse_result.is_reliable and parse_result.parseability_score < 20:
        warning_msg = parse_result.warnings[0] if parse_result.warnings else "Unable to extract readable text."
        raise HTTPException(status_code=400, detail=warning_msg)

    return JSONResponse(status_code=200, content={
        "text": parse_result.clean_text,
        "parseabilityScore": parse_result.parseability_score,
        "isReliable": parse_result.is_reliable,
        "detectedSections": parse_result.detected_sections,
        "warnings": parse_result.warnings,
        "fileType": parse_result.file_type
    })


@router.post("/resume/analyze-pdf")
async def resume_analyze_pdf(
    file: UploadFile = File(...),
    student_id: str = Form(...),
    job_description: Optional[str] = Form(None),
    _=Depends(verify_internal_key),
):
    """
    Accept a PDF file, extract text, then analyze.
    File type and size are validated before processing.
    """
    # Validate type
    if file.content_type not in ("application/pdf",):
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")
    content = await file.read()
    # 5MB limit
    if len(content) > 5 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="PDF exceeds 5 MB limit.")

    text, status = extract_text_from_pdf(content)
    if status == "image_only":
        return JSONResponse(
            status_code=200,
            content={
                "warning": "PDF appears to contain only images — no text could be extracted. Upload a text-based PDF.",
                "isAiGenerated": False,
            },
        )
    if status in ("empty", "error"):
        raise HTTPException(status_code=400, detail=f"Could not extract text from PDF: {text}")

    safe_text = truncate_text(text, max_chars=20_000)
    try:
        result = await analyze_resume(safe_text, job_description)
        return result
    except Exception as exc:
        logger.error(f"AI service error in resume_analyze_pdf: {exc}")
        raise HTTPException(status_code=503, detail="AI service temporarily unavailable. Please try again.")


# ── Career Guidance ────────────────────────────────────────────────────────────

@router.post("/career/guidance", response_model=CareerGuidanceResponse)
async def career_guidance_endpoint(
    payload: CareerGuidanceRequest,
    _=Depends(verify_internal_key),
):
    """
    Generate career guidance from student profile data.
    Does NOT alter ReadinessScore, Eligibility, or Job Match.
    """
    profile = payload.model_dump()
    try:
        result = await career_guidance(profile)
        return CareerGuidanceResponse(
            summary=result.get("summary", ""),
            strengths=result.get("strengths", []),
            gaps=result.get("gaps", []),
            recommendations=result.get("recommendations", []),
            shortTermActions=result.get("shortTermActions", result.get("short_term_actions", [])),
            longTermActions=result.get("longTermActions", result.get("long_term_actions", [])),
            confidence=result.get("confidence", "LOW"),
            isAiGenerated=True,
            promptVersion=result.get("promptVersion", "1.0"),
        )
    except ValueError as exc:
        raise HTTPException(status_code=502, detail=str(exc))
    except Exception as exc:
        logger.error(f"AI service error in career_guidance: {exc}")
        raise HTTPException(status_code=503, detail="AI service temporarily unavailable. Please try again.")


# ── Interview Practice ─────────────────────────────────────────────────────────

@router.post("/interview/questions", response_model=InterviewQuestionsResponse)
async def interview_questions(
    payload: InterviewQuestionsRequest,
    _=Depends(verify_internal_key),
):
    """
    Generate practice interview questions.
    Questions are AI-generated for practice purposes only — not real company questions.
    """
    try:
        result = await generate_interview_questions(
            role=payload.role,
            required_skills=payload.required_skills,
            interview_type=payload.interview_type,
            count=payload.count,
            drive_context=payload.drive_context,
        )
        questions = result.get("questions", [])
        return InterviewQuestionsResponse(
            questions=questions,
            isAiGenerated=True,
            promptVersion=result.get("promptVersion", "1.0"),
        )
    except ValueError as exc:
        raise HTTPException(status_code=502, detail=str(exc))
    except Exception as exc:
        logger.error(f"AI service error in interview_questions: {exc}")
        raise HTTPException(status_code=503, detail="AI service temporarily unavailable. Please try again.")


@router.post("/interview/evaluate", response_model=InterviewEvaluateResponse)
async def interview_evaluate(
    payload: InterviewEvaluateRequest,
    _=Depends(verify_internal_key),
):
    """
    Evaluate a practice interview answer.
    Advisory only — NOT an official hiring evaluation.
    """
    try:
        result = await evaluate_interview_answer(
            question=payload.question,
            answer=payload.answer,
            role=payload.role,
            topic=payload.topic,
        )
        eval_data = result.get("evaluation", {})
        return InterviewEvaluateResponse(
            evaluation={
                "relevance": eval_data.get("relevance", 5),
                "clarity": eval_data.get("clarity", 5),
                "technicalDepth": eval_data.get("technicalDepth", eval_data.get("technical_depth", 5)),
                "completeness": eval_data.get("completeness", 5),
                "overall": eval_data.get("overall", 5),
                "feedback": eval_data.get("feedback", "No feedback available."),
                "improvements": eval_data.get("improvements", []),
                "strengths": eval_data.get("strengths", []),
            },
            isAiGenerated=True,
            promptVersion=result.get("promptVersion", "1.0"),
        )
    except ValueError as exc:
        raise HTTPException(status_code=502, detail=str(exc))
    except Exception as exc:
        logger.error(f"AI service error in interview_evaluate: {exc}")
        raise HTTPException(status_code=503, detail="AI service temporarily unavailable. Please try again.")


# ── Drive Preparation ──────────────────────────────────────────────────────────

@router.post("/drive/preparation", response_model=DrivePreparationResponse)
async def drive_preparation(
    payload: DrivePreparationRequest,
    _=Depends(verify_internal_key),
):
    """
    Generate drive preparation advice.
    Does NOT alter eligibility, job match score, or readiness score.
    """
    context = payload.model_dump()
    try:
        result = await drive_preparation_advice(context)
        return DrivePreparationResponse(
            summary=result.get("summary", ""),
            readinessAssessment=result.get("readinessAssessment", result.get("readiness_assessment", "NEEDS_WORK")),
            priorities=result.get("priorities", []),
            suggestedTopics=result.get("suggestedTopics", result.get("suggested_topics", [])),
            interviewFocus=result.get("interviewFocus", result.get("interview_focus", [])),
            timelineAdvice=result.get("timelineAdvice", result.get("timeline_advice")),
            isAiGenerated=True,
            promptVersion=result.get("promptVersion", "1.0"),
        )
    except ValueError as exc:
        raise HTTPException(status_code=502, detail=str(exc))
    except Exception as exc:
        logger.error(f"AI service error in drive_preparation: {exc}")
        raise HTTPException(status_code=503, detail="AI service temporarily unavailable. Please try again.")
