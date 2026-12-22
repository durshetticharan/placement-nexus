/**
 * AI Service Client
 * Calls the internal FastAPI AI service from the Express backend.
 * The Express backend is the ONLY caller — frontend never reaches the AI service directly.
 * All AI keys and the internal service key are server-side env vars only.
 *
 * On Vercel Services, AI_SERVICE_URL is injected at runtime via the service binding
 * declared on `backend` in vercel.json — so always read it at call time, never at module load.
 */

export function getAiServiceUrl(): string {
  return process.env.AI_SERVICE_URL || 'http://localhost:8000';
}

export function getAiInternalKey(): string {
  return process.env.AI_INTERNAL_KEY || '';
}

export function buildAiServiceUrl(path: string): URL {
  const base = getAiServiceUrl();
  const normalizedBase = base.endsWith('/') ? base : `${base}/`;
  const normalizedPath = path.replace(/^\/+/, '');
  return new URL(normalizedPath, normalizedBase);
}

interface AIClientOptions {
  method?: string;
  path: string;
  body?: unknown;
}

async function aiRequest<T>(opts: AIClientOptions): Promise<T> {
  const { method = 'POST', path, body } = opts;
  const timeoutMs = parseInt(process.env.AI_TIMEOUT_SECONDS || '45', 10) * 1000;
  const url = buildAiServiceUrl(path);

  let res: Response;
  try {
    res = await fetch(url, {
      method,
      headers: {
        'Content-Type': 'application/json',
        'X-Internal-Key': getAiInternalKey(),
      },
      body: body !== undefined ? JSON.stringify(body) : undefined,
      signal: AbortSignal.timeout(timeoutMs),
    });
  } catch (err: any) {
    if (err?.name === 'TimeoutError' || err?.name === 'AbortError') {
      throw Object.assign(new Error('AI service request timed out'), {
        code: 'AI_TIMEOUT',
        statusCode: 504,
      });
    }
    throw Object.assign(new Error(`AI service unreachable: ${err?.message || err}`), {
      code: 'AI_UNAVAILABLE',
      statusCode: 503,
    });
  }

  const data = await res.text();
  let parsed: any;
  try {
    parsed = JSON.parse(data);
  } catch {
    throw Object.assign(new Error('AI service returned invalid JSON'), {
      code: 'AI_INVALID_RESPONSE',
      statusCode: 502,
    });
  }

  if (res.status >= 400) {
    throw Object.assign(new Error(parsed?.detail || 'AI service error'), {
      code: 'AI_SERVICE_ERROR',
      statusCode: res.status,
    });
  }

  return parsed as T;
}

export async function checkAIHealth(): Promise<{ status: string; provider: string }> {
  return aiRequest({ method: 'GET', path: '/health' });
}

export interface AIResumeResponse {
  atsScore?: number;
  ats_score?: number;
  extractedSkills?: string[];
  extracted_skills?: string[];
  missingSections?: string[];
  missing_sections?: string[];
  improvements?: string[];
  strengths?: string[];
  summary?: string;
  confidence?: string;
  jdRequiredSkills?: string[];
  jdPreferredSkills?: string[];
  jdKeywords?: string[];
  resumeKeywords?: string[];
  resumeExperience?: any[];
  resumeProjects?: any[];
  resumeEducation?: any[];
  resumeSections?: string[];
  jdExperienceRequirements?: string[];
  jdEducationRequirements?: string[];
  vectorSimilarity?: number;
  keywordMatchScore?: number;
  categoryBreakdown?: any[];
  missingKeywordsDetails?: any[];
}

export interface AIResumeMatchResponse {
  matchPercentage: number;
  vectorSimilarity: number;
  keywordMatchScore: number;
  experienceRelevanceScore: number;
  projectRelevanceScore: number;
  matchedKeywordsCount: number;
  totalJdKeywordsCount: number;
  matchedKeywords: string[];
  missingKeywords: string[];
  missingKeywordsDetails: Array<{ name: string; category: string; importance: string }>;
  categoryBreakdown: Array<{ category: string; matchedCount: number; totalCount: number; percentage: number }>;
  suggestions: string[];
  methodology: string;
  isAiGenerated: boolean;
}

export async function matchResumeToJd(payload: {
  resume_text: string;
  job_description: string;
  student_id?: string;
}): Promise<AIResumeMatchResponse> {
  return aiRequest<AIResumeMatchResponse>({ path: '/ai/resume/match', body: payload });
}

export async function analyzeResume(payload: {
  resume_text: string;
  student_id: string;
  job_description?: string;
}): Promise<AIResumeResponse> {
  return aiRequest<AIResumeResponse>({ path: '/ai/resume/analyze', body: payload });
}

export interface AICareerResponse {
  summary?: string;
  strengths?: string[];
  gaps?: string[];
  recommendations?: string[];
  shortTermActions?: string[];
  short_term_actions?: string[];
  longTermActions?: string[];
  long_term_actions?: string[];
  confidence?: string;
  promptVersion?: string;
}

export async function getCareerGuidance(payload: {
  student_id: string;
  current_skills: string[];
  career_goal?: string;
  skill_gaps: string[];
  readiness_score?: number;
  cgpa?: number;
  graduation_year?: number;
  placement_status?: string;
}): Promise<AICareerResponse> {
  return aiRequest<AICareerResponse>({ path: '/ai/career/guidance', body: payload });
}

export interface AIInterviewQuestionsResponse {
  questions?: any[];
  promptVersion?: string;
  [key: string]: any;
}

export async function generateInterviewQuestions(payload: {
  role: string;
  required_skills: string[];
  interview_type: string;
  count: number;
  drive_context?: string;
}): Promise<AIInterviewQuestionsResponse> {
  return aiRequest<AIInterviewQuestionsResponse>({ path: '/ai/interview/questions', body: payload });
}

export interface AIInterviewEvaluateResponse {
  evaluation?: {
    relevance?: number;
    clarity?: number;
    technicalDepth?: number;
    technical_depth?: number;
    completeness?: number;
    overall?: number;
    feedback?: string;
    improvements?: string[];
    strengths?: string[];
  };
  promptVersion?: string;
}

export async function evaluateInterviewAnswer(payload: {
  question: string;
  answer: string;
  role: string;
  topic?: string;
}): Promise<AIInterviewEvaluateResponse> {
  return aiRequest<AIInterviewEvaluateResponse>({ path: '/ai/interview/evaluate', body: payload });
}

export interface AIDrivePrepResponse {
  summary?: string;
  readinessAssessment?: string;
  readiness_assessment?: string;
  priorities?: string[];
  suggestedTopics?: string[];
  suggested_topics?: string[];
  interviewFocus?: string[];
  interview_focus?: string[];
  timelineAdvice?: string;
  timeline_advice?: string;
  promptVersion?: string;
}

export async function getDrivePreparationAdvice(payload: {
  student_id: string;
  drive_role: string;
  drive_description?: string;
  required_skills: string[];
  preferred_skills: string[];
  student_skills: string[];
  skill_gaps: string[];
  readiness_score?: number;
  preparation_progress?: number;
}): Promise<AIDrivePrepResponse> {
  return aiRequest<AIDrivePrepResponse>({ path: '/ai/drive/preparation', body: payload });
}
