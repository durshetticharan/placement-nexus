"""
OPTIO Resume Document Parser & Normalization Engine
Phase 2 Implementation

Capabilities:
1. Robust PDF extraction via PyMuPDF (fitz) + stream fallback.
2. DOCX extraction via python-docx + zipfile/xml fallback.
3. Detects empty, truncated (<100 chars), scanned image-only PDFs, and malformed files.
4. Preserves section headings, bullet points, education, skills, projects, certifications, experience.
5. Returns extraction warnings and a deterministic Parseability Score (0-100).
"""
from __future__ import annotations

import io
import re
import zipfile
import xml.etree.ElementTree as ET
from typing import Dict, List, Optional, Tuple, Any


# Standard Section Headers to identify
STANDARD_SECTIONS = {
    "contact": ["contact", "personal details", "profile", "contact information", "phone", "email"],
    "summary": ["summary", "professional summary", "career objective", "objective", "about me", "overview"],
    "skills": ["skills", "technical skills", "core competencies", "technologies", "tech stack", "tools", "toolkit", "competencies"],
    "experience": ["experience", "work experience", "employment history", "professional experience", "work history", "internships"],
    "projects": ["projects", "personal projects", "academic projects", "key projects", "portfolio"],
    "education": ["education", "academic background", "qualifications", "academic qualifications", "degrees"],
    "certifications": ["certifications", "licenses", "certificates", "courses", "accreditations"],
    "achievements": ["achievements", "awards", "honors", "accomplishments", "publications"]
}


class DocumentParseResult:
    def __init__(
        self,
        raw_text: str = "",
        clean_text: str = "",
        sections: Optional[Dict[str, str]] = None,
        detected_sections: Optional[List[str]] = None,
        parseability_score: int = 0,
        is_reliable: bool = True,
        warnings: Optional[List[str]] = None,
        file_type: str = "text"
    ):
        self.raw_text = raw_text
        self.clean_text = clean_text
        self.sections = sections or {}
        self.detected_sections = detected_sections or []
        self.parseability_score = parseability_score
        self.is_reliable = is_reliable
        self.warnings = warnings or []
        self.file_type = file_type

    def to_dict(self) -> Dict[str, Any]:
        return {
            "cleanText": self.clean_text,
            "detectedSections": self.detected_sections,
            "sections": self.sections,
            "parseabilityScore": self.parseability_score,
            "isReliable": self.is_reliable,
            "warnings": self.warnings,
            "fileType": self.file_type,
        }


def extract_text_from_docx_bytes(content: bytes) -> Tuple[str, str]:
    """
    Extract text from DOCX byte stream.
    Tries python-docx first; falls back to pure Python zipfile + xml.
    """
    if not content or len(content) == 0:
        return ("", "empty")

    # 1. Try python-docx
    try:
        from docx import Document
        doc = Document(io.BytesIO(content))
        paragraphs: List[str] = []
        for p in doc.paragraphs:
            if p.text.strip():
                paragraphs.append(p.text.strip())
        
        # Also extract table text
        for table in doc.tables:
            for row in table.rows:
                row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                if row_text:
                    paragraphs.append(row_text)
                    
        full_text = "\n".join(paragraphs).strip()
        if full_text:
            return (full_text, "ok")
    except Exception:
        pass

    # 2. Pure Python zipfile fallback
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as z:
            if "word/document.xml" in z.namelist():
                xml_content = z.read("word/document.xml")
                root = ET.fromstring(xml_content)
                # w:p represents paragraphs, w:t represents text
                paragraphs = []
                namespaces = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
                for p in root.findall(".//w:p", namespaces):
                    texts = [node.text for node in p.findall(".//w:t", namespaces) if node.text]
                    if texts:
                        paragraphs.append("".join(texts))
                
                full_text = "\n".join(paragraphs).strip()
                if full_text:
                    return (full_text, "ok")
    except Exception as exc:
        return ("", f"docx_error: {exc}")

    return ("", "error")


def extract_text_from_pdf_bytes(content: bytes) -> Tuple[str, str]:
    """
    Extract text from PDF byte stream using PyMuPDF (fitz) with fallbacks.
    Returns (text, status) where status is 'ok', 'image_only', 'empty', or 'error'.
    """
    if not content or len(content) == 0:
        return ("", "empty")

    # 1. Try PyMuPDF
    try:
        import pymupdf as fitz
        doc = fitz.open(stream=io.BytesIO(content), filetype="pdf")
        pages: List[str] = []
        for page in doc:
            page_text = page.get_text("text")
            if page_text.strip():
                pages.append(page_text.strip())
        doc.close()
        full_text = "\n\n".join(pages).strip()
        if full_text and len(full_text) >= 30:
            return (full_text, "ok")
        elif len(pages) > 0 and len(full_text) < 30:
            return ("", "image_only")
    except Exception:
        pass

    # 2. Try pypdf fallback
    try:
        import pypdf
        reader = pypdf.PdfReader(io.BytesIO(content))
        pages = [p.extract_text() or "" for p in reader.pages]
        full_text = "\n\n".join(p for p in pages if p.strip()).strip()
        if full_text and len(full_text) >= 30:
            return (full_text, "ok")
    except Exception:
        pass

    # 3. Raw PDF stream Tj / TJ regex extraction
    try:
        raw = content.decode("latin1", errors="ignore")
        text_pieces = re.findall(r"\(([^)]+)\)\s*Tj", raw)
        if not text_pieces:
            for arr in re.findall(r"\[(.*?)\]\s*TJ", raw):
                text_pieces.extend(re.findall(r"\(([^)]+)\)", arr))
        raw_text = " ".join(text_pieces).strip()
        if len(raw_text) >= 50:
            return (raw_text, "ok")
    except Exception:
        pass

    return ("", "image_only")


def normalize_whitespace_and_bullets(text: str) -> str:
    """Normalize bullet characters, line breaks, and excessive whitespace."""
    if not text:
        return ""

    # Standardize bullet characters to uniform hyphen
    text = re.sub(r"[•●○■◆▪▸►–—]\s*", "\n- ", text)
    
    # Normalize carriage returns
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    
    # Replace tabs and multiple spaces with a single space
    lines = text.split("\n")
    cleaned_lines: List[str] = []
    for line in lines:
        cleaned_line = re.sub(r"[ \t]+", " ", line).strip()
        if cleaned_line:
            cleaned_lines.append(cleaned_line)
            
    return "\n".join(cleaned_lines)


def segment_resume_sections(clean_text: str) -> Tuple[Dict[str, str], List[str]]:
    """
    Segment clean resume text into categorized sections.
    Preserves headings and content under each section.
    """
    lines = clean_text.split("\n")
    sections: Dict[str, List[str]] = {}
    detected_sections: List[str] = []
    current_section: Optional[str] = None

    # Compile regex for section headers
    section_patterns: Dict[str, re.Pattern] = {}
    for sec_key, keywords in STANDARD_SECTIONS.items():
        pattern_str = r"^(?:" + "|".join(re.escape(k) for k in keywords) + r")\b.*$"
        section_patterns[sec_key] = re.compile(pattern_str, re.IGNORECASE)

    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue

        # Check if line looks like a header (short length, no trailing punctuation except colon)
        is_header = False
        matched_sec: Optional[str] = None
        
        if len(stripped) < 45 and not stripped.endswith((".", ",", ";")):
            clean_header = stripped.rstrip(":")
            for sec_key, pattern in section_patterns.items():
                if pattern.match(clean_header):
                    matched_sec = sec_key
                    is_header = True
                    break

        if is_header and matched_sec:
            current_section = matched_sec
            if current_section not in sections:
                sections[current_section] = []
                detected_sections.append(current_section.capitalize())
            # Capture any inline content after colon (e.g. "Skills: Python, React")
            if ":" in stripped:
                inline = stripped.split(":", 1)[1].strip()
                if inline:
                    sections[current_section].append(inline)
            continue

        if current_section:
            sections[current_section].append(stripped)
        else:
            # Lines before first explicit section belong to contact/header
            if "contact" not in sections:
                sections["contact"] = []
                detected_sections.append("Contact")
            sections["contact"].append(stripped)

    # Flatten lists to joined strings
    flattened_sections = {k: "\n".join(v) for k, v in sections.items()}
    return flattened_sections, detected_sections


def parse_and_validate_document(
    content: bytes,
    filename: str = "resume.pdf"
) -> DocumentParseResult:
    """
    Main entry point for document extraction and parseability validation.
    Detects format from filename or magic bytes.
    """
    warnings: List[str] = []
    file_type = "pdf"
    lower_fn = filename.lower()

    if lower_fn.endswith(".docx") or lower_fn.endswith(".doc"):
        file_type = "docx"
        raw_text, status = extract_text_from_docx_bytes(content)
    elif lower_fn.endswith(".txt") or lower_fn.endswith(".text") or (not content.startswith(b"%PDF-") and not content.startswith(b"PK\x03\x04")):
        file_type = "text"
        try:
            raw_text = content.decode("utf-8", errors="ignore")
            status = "ok" if len(raw_text.strip()) > 0 else "empty"
        except Exception:
            raw_text = ""
            status = "empty"
    else:
        file_type = "pdf"
        raw_text, status = extract_text_from_pdf_bytes(content)

    # Validation checks
    if status == "empty" or not content or len(content) == 0:
        return DocumentParseResult(
            raw_text="",
            clean_text="",
            parseability_score=0,
            is_reliable=False,
            warnings=["Uploaded document is completely empty (0 bytes)."],
            file_type=file_type
        )

    if status == "image_only" or (len(raw_text.strip()) < 50 and status == "ok"):
        return DocumentParseResult(
            raw_text=raw_text,
            clean_text="",
            parseability_score=10,
            is_reliable=False,
            warnings=[
                "The uploaded PDF appears to be a scanned image or lacks a selectable text layer. "
                "OPTIO ATS requires a text-based PDF or Word document to analyze accurately."
            ],
            file_type=file_type
        )

    clean_text = normalize_whitespace_and_bullets(raw_text)
    char_count = len(clean_text)
    word_count = len(clean_text.split())

    if char_count < 120 or word_count < 25:
        warnings.append(
            "Resume text appears unusually short or truncated. Some sections may be missing."
        )

    # Section segmentation
    sections, detected_sections = segment_resume_sections(clean_text)

    # Calculate Parseability Score (0 - 100)
    score = 0
    if char_count >= 200:
        score += 30
    elif char_count >= 100:
        score += 15

    # Check for fundamental sections
    has_contact = "contact" in sections or any(s in detected_sections for s in ["Contact", "Profile"])
    has_skills = "skills" in sections
    has_experience = "experience" in sections
    has_projects = "projects" in sections
    has_education = "education" in sections

    if has_contact:
        score += 15
    if has_skills:
        score += 20
    if has_experience or has_projects:
        score += 20
    if has_education:
        score += 15

    # Parse warnings for missing core sections
    missing: List[str] = []
    if not has_skills:
        missing.append("Skills")
    if not has_experience and not has_projects:
        missing.append("Experience/Projects")
    if not has_education:
        missing.append("Education")

    if missing:
        warnings.append(f"Standard sections not clearly identified: {', '.join(missing)}.")

    is_reliable = score >= 40 and char_count >= 100

    return DocumentParseResult(
        raw_text=raw_text,
        clean_text=clean_text,
        sections=sections,
        detected_sections=detected_sections,
        parseability_score=min(100, score),
        is_reliable=is_reliable,
        warnings=warnings,
        file_type=file_type
    )
