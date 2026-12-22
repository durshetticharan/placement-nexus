/**
 * ats.controller.ts
 *
 * Thin HTTP handler for the ATS resume-analysis endpoint.
 *
 * Responsibilities:
 *  1. Auth + input validation
 *  2. PDF text extraction via the AI service
 *  3. Request deduplication & caching
 *  4. Delegates all business logic to ats.service
 *  5. Returns the JSON response
 *
 * No scoring math, no skill normalization — that lives in ats.service.ts.
 */

import { Request, Response, NextFunction } from 'express';
import crypto from 'crypto';
import { PrismaClient } from '@prisma/client';
import * as atsService from '../services/ats.service';
import { extractTextFromPdf } from '../utils/pdfExtractor';

const prisma = new PrismaClient();
const AI_SERVICE_URL = process.env.AI_SERVICE_URL || 'http://localhost:8000';
const AI_INTERNAL_KEY = process.env.AI_INTERNAL_KEY || '';

// ── Caching & Deduplication ──────────────────────────────────────────────────

const atsCache = new Map<string, any>();
const inFlightRequests = new Map<string, Promise<any>>();

// ── Controller ───────────────────────────────────────────────────────────────

export const analyzeResume = async (
  req: Request,
  res: Response,
  next: NextFunction,
): Promise<void> => {
  try {
    // ── 1. Auth & Validation ─────────────────────────────────────────────
    if (!req.user || req.user.role !== 'STUDENT') {
      const err: any = new Error('Unauthorized');
      err.statusCode = 403;
      err.code = 'FORBIDDEN';
      throw err;
    }

    const { jobDescription, resumeText: rawResumeText, resume_text } = req.body;
    if (!jobDescription || jobDescription.trim().length === 0) {
      const err: any = new Error('Job description is required.');
      err.statusCode = 400;
      err.code = 'VALIDATION_ERROR';
      throw err;
    }

    const mode = process.env.ATS_EXTRACTION_MODE || 'deterministic';
    const version = process.env.ATS_EXTRACTION_VERSION || 'v1';

    let resumeText = (rawResumeText || resume_text || '').trim();

    // ── 2. PDF / DOCX Text Extraction (if file uploaded) ─────────────────
    if (req.file && req.file.buffer) {
      const isDocx =
        req.file.originalname?.toLowerCase().endsWith('.docx') ||
        req.file.originalname?.toLowerCase().endsWith('.doc') ||
        req.file.mimetype ===
          'application/vnd.openxmlformats-officedocument.wordprocessingml.document';

      if (!isDocx) {
        // 2a. Primary: In-process direct PDF extraction
        try {
          const extraction = await extractTextFromPdf(req.file.buffer);
          if (extraction.success && extraction.text.trim().length >= 10) {
            resumeText = extraction.text;
          }
        } catch (inProcessErr) {
          console.warn('In-process PDF extraction notice:', inProcessErr);
        }
      }

      // 2b. Secondary / DOCX: Call AI service /ai/resume/extract-text
      if (!resumeText || resumeText.length < 10) {
        try {
          const form = new FormData();
          const mimeType = isDocx
            ? 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
            : 'application/pdf';
          const fileBlob = new Blob([new Uint8Array(req.file.buffer)], {
            type: mimeType,
          });
          form.append(
            'file',
            fileBlob,
            req.file.originalname || (isDocx ? 'resume.docx' : 'resume.pdf'),
          );

          const extractRes = await fetch(`${AI_SERVICE_URL}/ai/resume/extract-text`, {
            method: 'POST',
            headers: { 'X-Internal-Key': AI_INTERNAL_KEY },
            body: form,
            signal: AbortSignal.timeout(10000),
          });

          if (extractRes.ok) {
            const extractData: any = await extractRes.json();
            if (extractData?.text && extractData.text.trim().length > 0) {
              resumeText = extractData.text;
            }
          }
        } catch (_aiErr) {
          // AI service unavailable or timed out — fallback continues
        }
      }
    }

    if (!resumeText || resumeText.trim().length === 0) {
      const err: any = new Error(
        'Unable to extract readable text from this document. Please ensure your PDF or DOCX contains selectable text (not scanned images).',
      );
      err.statusCode = 400;
      err.code = 'VALIDATION_ERROR';
      throw err;
    }

    // ── 3. Cache Check ───────────────────────────────────────────────────
    const normalizedResume = resumeText.trim().toLowerCase();
    const normalizedJd = jobDescription.trim().toLowerCase();
    const cacheKeyRaw = `${normalizedResume}|${normalizedJd}|${version}|${mode}`;
    const cacheKey = crypto
      .createHash('sha256')
      .update(cacheKeyRaw)
      .digest('hex');

    if (atsCache.has(cacheKey)) {
      res.status(200).json({ success: true, data: atsCache.get(cacheKey) });
      return;
    }

    if (inFlightRequests.has(cacheKey)) {
      const data = await inFlightRequests.get(cacheKey);
      res.status(200).json({ success: true, data });
      return;
    }

    // ── 4. Analyze (delegated to service) ────────────────────────────────
    const userId =
      (req.user as any).userId || (req.user as any).id || 'unknown';

    const analysisPromise = atsService.analyzeResume(
      resumeText,
      jobDescription,
      userId,
      mode,
      version,
    );

    inFlightRequests.set(cacheKey, analysisPromise);
    const data = await analysisPromise;
    inFlightRequests.delete(cacheKey);
    atsCache.set(cacheKey, data);

    // ── 5. PostgreSQL Persistence (Prisma) ──────────────────────────────
    try {
      const student = await prisma.student.findUnique({
        where: { userId },
        include: { resumes: true },
      });
      if (student) {
        let resumeRecord = student.resumes?.[0];
        if (!resumeRecord) {
          resumeRecord = await prisma.resume.create({
            data: {
              studentId: student.id,
              fileName: req.file?.originalname || 'uploaded_resume.pdf',
              fileUrl: 'memory://buffer',
              fileSizeBytes: req.file?.buffer?.length || resumeText.length,
              isPrimary: true,
            },
          });
        }
        await prisma.resumeAnalysis.create({
          data: {
            resumeId: resumeRecord.id,
            studentId: student.id,
            status: 'COMPLETED',
            atsScore: data.atsScore,
            extractedSkills: data.extractedSkills || [],
            missingSections: data.missingSections || [],
            keywordAnalysis: {
              matchedKeywords: data.matchedKeywords || [],
              jdKeywords: data.jdKeywords || [],
              categoryBreakdown: (data.categoryBreakdown as any) || [],
            } as any,
            suggestions: data.improvements ? ({ list: data.improvements } as any) : undefined,
            isAiGenerated: false,
            completedAt: new Date(),
          },
        });
      }
    } catch (dbErr) {
      console.warn('Notice: ATS analysis history DB persistence catch:', dbErr);
    }

    // ── 6. Response ──────────────────────────────────────────────────────
    res.status(200).json({ success: true, data });
  } catch (error) {
    next(error);
  }
};

export const matchResume = async (
  req: Request,
  res: Response,
  next: NextFunction,
): Promise<void> => {
  try {
    if (!req.user || req.user.role !== 'STUDENT') {
      const err: any = new Error('Unauthorized');
      err.statusCode = 403;
      err.code = 'FORBIDDEN';
      throw err;
    }

    const { jobDescription, resumeText: rawResumeText, resume_text } = req.body;
    if (!jobDescription || jobDescription.trim().length === 0) {
      const err: any = new Error('Job description is required.');
      err.statusCode = 400;
      err.code = 'VALIDATION_ERROR';
      throw err;
    }

    let resumeText = (rawResumeText || resume_text || '').trim();

    // Extract from PDF if uploaded
    if (req.file && req.file.buffer) {
      try {
        const extraction = await extractTextFromPdf(req.file.buffer);
        if (extraction.success && extraction.text.trim().length >= 10) {
          resumeText = extraction.text;
        }
      } catch (e) {
        console.warn('PDF extraction notice:', e);
      }
    }

    if (!resumeText || resumeText.trim().length === 0) {
      const err: any = new Error('Unable to extract readable text from resume. Please enter text or upload a valid PDF.');
      err.statusCode = 400;
      err.code = 'VALIDATION_ERROR';
      throw err;
    }

    const userId = (req.user as any).userId || (req.user as any).id || 'unknown';
    const data = await atsService.matchResumeToJd(resumeText, jobDescription, userId);
    res.status(200).json({ success: true, data });
  } catch (error) {
    next(error);
  }
};

