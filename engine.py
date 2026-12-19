"""NoticeWise intelligence engine.

Extracts text from digital PDFs, scanned PDFs and images; summarises notices in
plain English; detects and classifies dates; builds checklists; exports ICS.
Never invents facts that are absent from the source notice.
"""
from __future__ import annotations

import hashlib
import io
import os
import re
import shutil
import subprocess
import tempfile
import uuid
from datetime import date, datetime, timedelta, timezone
from difflib import SequenceMatcher, unified_diff
from typing import Any

import fitz
from dateutil import parser as dateparser
from PIL import Image, ImageEnhance, ImageFilter, ImageOps

ALLOWED_EXT = {".pdf", ".jpg", ".jpeg", ".png"}
MAX_BYTES = 15 * 1024 * 1024
MAX_PAGES = 20
MIN_DIGITAL_CHARS = 40


def _find_tesseract() -> str | None:
    found = shutil.which("tesseract")
    if found:
        return found
    # Windows installers often leave tesseract off PATH in a fresh terminal.
    for candidate in (
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Tesseract-OCR\tesseract.exe"),
    ):
        if candidate and os.path.isfile(candidate):
            return candidate
    return None


TESSERACT = _find_tesseract()

MONTHS = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3,
    "apr": 4, "april": 4, "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7,
    "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9, "oct": 10,
    "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
}
MONTH_RE = r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
ORD = r"(?:st|nd|rd|th)?"

DATE_PATTERNS = [
    re.compile(rf"\b(?P<d>\d{{1,2}}){ORD}\s+(?P<mon>{MONTH_RE})\,?\s+(?P<y>\d{{4}})\b", re.I),
    re.compile(rf"\b(?P<mon>{MONTH_RE})\s+(?P<d>\d{{1,2}}){ORD}\,?\.?\s+(?P<y>\d{{4}})\b", re.I),
    re.compile(rf"\b(?P<d>\d{{1,2}}){ORD}\s+(?P<mon>{MONTH_RE})\,?\s+(?P<y>\d{{2}})\b", re.I),
    re.compile(rf"\b(?P<d>\d{{1,2}}){ORD}\s+(?P<mon>{MONTH_RE})\b(?!\s*,?\s*\d{{2,4}})", re.I),
    re.compile(rf"\b(?P<mon>{MONTH_RE})\s+(?P<d>\d{{1,2}}){ORD}\b(?!\s*,?\s*\d{{2,4}})", re.I),
    re.compile(r"\b(?P<y>\d{4})-(?P<m>\d{2})-(?P<d>\d{2})\b"),
    re.compile(r"\b(?P<a>\d{1,2})[./-](?P<b>\d{1,2})[./-](?P<y>\d{2,4})\b"),
    re.compile(r"\b(?P<a>\d{1,2})[./-](?P<b>\d{1,2})[./-](?P<y>\d{2})\b"),
]

RANGE_PATTERNS = [
    re.compile(
        rf"\b(?:from|between)\s+(?P<d1>\d{{1,2}}){ORD}\s+(?P<m1>{MONTH_RE})\,?\s*(?P<y1>\d{{4}})?\s+(?:to|and|until|till|-)\s+(?P<d2>\d{{1,2}}){ORD}\s+(?P<m2>{MONTH_RE})\,?\s*(?P<y2>\d{{4}})?\b",
        re.I,
    ),
    re.compile(
        rf"\b(?P<d1>\d{{1,2}}){ORD}\s*(?:to|-|–|—)\s*(?P<d2>\d{{1,2}}){ORD}\s+(?P<mon>{MONTH_RE})\,?\s*(?P<y>\d{{4}})?\b",
        re.I,
    ),
    re.compile(
        rf"\b(?P<m1>{MONTH_RE})\s+(?P<d1>\d{{1,2}}){ORD}\s*(?:to|-|–|—)\s*(?:(?P<m2>{MONTH_RE})\s+)?(?P<d2>\d{{1,2}}){ORD}\,?\s*(?P<y>\d{{4}})?\b",
        re.I,
    ),
]

CATEGORY_RULES = [
    ("fee_deadline", re.compile(r"\b(fee|fees|payment|pay(?:ment)?|challan|tuition|fine)\b", re.I)),
    ("registration_deadline", re.compile(r"\b(regist(?:er|ration)|enrol(?:l|ment)|application)\b", re.I)),
    ("assignment_deadline", re.compile(r"\b(assignment|project report|homework)\b", re.I)),
    ("examination", re.compile(r"\b(exam(?:ination)?s?|test|viva|practical|semester end|paper|timetable|time table)\b", re.I)),
    ("event", re.compile(r"\b(event|workshop|seminar|orientation|programme|program|fest|induction|ceremony|meeting|webinar)\b", re.I)),
    ("document_deadline", re.compile(r"\b(document|verification|upload|certificate|marksheet|admit card|hall ticket|sanction letter)\b", re.I)),
    ("deadline", re.compile(r"\b(last date|deadline|due date|on or before|not later than|closing date|final date|expires?)\b", re.I)),
    ("start_date", re.compile(r"\b(start(?:s|ing)?|begin(?:s|ning)?|commence(?:s|ment)?|opens?|available|download from|from)\b", re.I)),
    ("end_date", re.compile(r"\b(end(?:s|ing)?|closes?|until|till|upto|up to)\b", re.I)),
]

DEADLINE_HINTS = re.compile(
    r"\b(last date|deadline|due date|on or before|not later than|closing date|final date|must .{0,40} by|before)\b",
    re.I,
)
NOTICE_CATEGORIES = [
    ("examination", re.compile(r"\b(exam(?:ination)?s?|timetable|time table|hall ticket|admit card)\b", re.I)),
    ("registration", re.compile(r"\b(regist(?:er|ration)|enrol(?:l|ment))\b", re.I)),
    ("fees", re.compile(r"\b(fee|fees|payment|tuition|dues)\b", re.I)),
    ("admission", re.compile(r"\b(admission|counselling|counseling|allotment|document verification)\b", re.I)),
    ("events", re.compile(r"\b(workshop|seminar|orientation|fest|induction|cultural|sports meet)\b", re.I)),
    ("scholarship", re.compile(r"\b(scholarship|stipend|fellowship)\b", re.I)),
]

ACTION_RE = re.compile(
    r"\b(must|shall|should|required to|need to|needs to|are advised to|is advised to|"
    r"have to|has to|mandatory|compulsory|submit|register|pay|upload|bring|carry|"
    r"collect|download|report to|appear|attend|fill|complete|verify)\b",
    re.I,
)
CONSEQUENCE_RE = re.compile(
    r"\b(late fee|fine|penalt(?:y|ies)|will not be (?:allowed|permitted)|shall not be|"
    r"debarred|withheld|cancel(?:led|lation)|disqualif|absent|failure to|if .{0,30} fail)\b",
    re.I,
)
DOCUMENT_RE = re.compile(
    r"\b(aadhaar|aadhar|marksheet|mark sheet|certificate|id card|identity card|"
    r"photograph|passport|transfer certificate|migration|bonafide|admit card|"
    r"hall ticket|fee receipt|caste certificate|income certificate|documents?)\b",
    re.I,
)
AUDIENCE_RE = re.compile(
    r"\b((?:all\s+)?(?:newly admitted\s+)?(?:b\.?\s*tech|m\.?\s*tech|mba|mca|bca|bba|b\.?\s*sc|m\.?\s*sc)?"
    r"\s*(?:students?|candidates?|applicants?|scholars?)(?:\s+of\s+[^.]{0,40})?)",
    re.I,
)
LETTERHEAD_RE = re.compile(
    r"^(riverside institute|office of academic|sample notice|sd/-|controller of examinations)",
    re.I,
)
ISSUED_DATE_RE = re.compile(r"^\s*(date|issued on|dated)\s*:", re.I)
CONSEQUENCE_ONLY_RE = re.compile(
    r"\b(shall not be|will not be|may have their|who fail to|who do not|failure to)\b",
    re.I,
)


class NoticeError(ValueError):
    pass


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def sniff_kind(path: str, filename: str) -> str:
    ext = os.path.splitext(filename)[1].lower()
    if ext not in ALLOWED_EXT:
        raise NoticeError("Unsupported file type. Upload a PDF, JPG, JPEG or PNG notice.")
    with open(path, "rb") as f:
        header = f.read(16)
    if not header:
        raise NoticeError("The uploaded file is empty.")
    if header.startswith(b"%PDF"):
        return "pdf"
    if header.startswith(b"\xff\xd8\xff"):
        return "image"
    if header.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image"
    raise NoticeError("The file is corrupted or is not a valid PDF/image.")


def validate_size(path: str) -> None:
    size = os.path.getsize(path)
    if size <= 0:
        raise NoticeError("The uploaded file is empty.")
    if size > MAX_BYTES:
        raise NoticeError("File is larger than 15 MB. Please upload a smaller notice.")


def _clean_text(text: str) -> str:
    text = text.replace("\x00", " ")
    text = text.replace("\u00a0", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


HEADING_RE = re.compile(
    r"^(notice|notification|circular|end semester|ref\s*:|date\s*:|sd/-)",
    re.I,
)


def unwrap_text(text: str) -> str:
    """Join visual line wraps so sentences stay intact."""
    text = re.sub(r"\bRs\.\s*", "Rs ", text or "")
    text = re.sub(r"\bNo\.\s*", "No ", text)
    lines = [ln.strip() for ln in text.splitlines()]
    merged: list[str] = []
    buf = ""
    for ln in lines:
        if not ln:
            if buf:
                merged.append(buf)
                buf = ""
            continue
        heading = bool(HEADING_RE.match(ln) or LETTERHEAD_RE.search(ln) or (ln.isupper() and len(ln) <= 90))
        buf_heading = bool(buf and (HEADING_RE.match(buf) or LETTERHEAD_RE.search(buf) or (buf.isupper() and len(buf) <= 90)))
        if buf and not buf_heading and not heading and not re.search(r"[.!?]$", buf) and not ISSUED_DATE_RE.match(ln) and not ln.lower().startswith("ref"):
            buf = f"{buf} {ln}"
        else:
            if buf:
                merged.append(buf)
            buf = ln
    if buf:
        merged.append(buf)
    return "\n".join(merged)


def _usable_chars(text: str) -> int:
    return len(re.findall(r"[A-Za-z0-9]", text or ""))


def _ocr_image(image: Image.Image) -> str:
    if not TESSERACT:
        raise NoticeError("Tesseract OCR is not installed. Install tesseract to process scanned notices.")
    work = image.convert("L")
    work = ImageOps.autocontrast(work)
    work = ImageEnhance.Contrast(work).enhance(1.4)
    work = work.filter(ImageFilter.SHARPEN)
    if min(work.size) < 900:
        scale = 900 / min(work.size)
        work = work.resize((int(work.width * scale), int(work.height * scale)), Image.Resampling.LANCZOS)
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
        tmp_path = tmp.name
        work.save(tmp_path, format="PNG")
    try:
        proc = subprocess.run(
            [TESSERACT, tmp_path, "stdout", "-l", "eng", "--psm", "6"],
            capture_output=True, text=True, timeout=60,
        )
        if proc.returncode != 0:
            raise NoticeError("OCR failed on this notice. Try a clearer scan or photo.")
        return _clean_text(proc.stdout)
    except subprocess.TimeoutExpired as exc:
        raise NoticeError("OCR timed out. Try a smaller or clearer file.") from exc
    finally:
        os.unlink(tmp_path)


def _ocr_pixmap(page: fitz.Page) -> str:
    pix = page.get_pixmap(dpi=220, alpha=False)
    image = Image.open(io.BytesIO(pix.tobytes("png")))
    return _ocr_image(image)


def extract_document(path: str, filename: str) -> dict[str, Any]:
    validate_size(path)
    kind = sniff_kind(path, filename)
    pages: list[dict[str, Any]] = []

    if kind == "image":
        try:
            image = Image.open(path)
            image.load()
        except Exception as exc:
            raise NoticeError("The image could not be opened. It may be corrupted.") from exc
        text = _ocr_image(image)
        if _usable_chars(text) < 12:
            raise NoticeError("No readable text was found in this image. Try a clearer photo of the notice.")
        pages.append({"page": 1, "text": text, "method": "ocr"})
        method = "ocr"
    else:
        try:
            doc = fitz.open(path)
        except Exception as exc:
            raise NoticeError("The PDF could not be opened. It may be corrupted or password-protected.") from exc
        if doc.is_encrypted:
            try:
                doc.authenticate("")
            except Exception as exc:
                raise NoticeError("This PDF is password-protected and cannot be processed.") from exc
        if doc.page_count == 0:
            raise NoticeError("The PDF has no pages.")
        if doc.page_count > MAX_PAGES:
            raise NoticeError(f"Notices longer than {MAX_PAGES} pages are not supported in this prototype.")
        ocr_pages = 0
        digital_pages = 0
        for i, page in enumerate(doc, start=1):
            digital = _clean_text(page.get_text("text"))
            if _usable_chars(digital) >= MIN_DIGITAL_CHARS:
                pages.append({"page": i, "text": digital, "method": "digital"})
                digital_pages += 1
            else:
                ocr_text = _ocr_pixmap(page)
                pages.append({"page": i, "text": ocr_text, "method": "ocr"})
                ocr_pages += 1
        doc.close()
        if not any(_usable_chars(p["text"]) >= 12 for p in pages):
            raise NoticeError("No readable text was found in this PDF.")
        if ocr_pages and digital_pages:
            method = "mixed"
        elif ocr_pages:
            method = "ocr"
        else:
            method = "digital"

    full_text = "\n\n".join(f"[Page {p['page']}]\n{p['text']}" for p in pages)
    return {
        "kind": kind,
        "method": method,
        "pages": pages,
        "text": full_text,
        "plain_text": "\n\n".join(p["text"] for p in pages),
    }


def _sentences(text: str) -> list[str]:
    protected = re.sub(r"\bRs\.\s*", "Rs ", text or "")
    parts = re.split(r"(?<=[.!?])\s+|\n+", unwrap_text(protected))
    out = []
    for part in parts:
        s = re.sub(r"\s+", " ", part).strip(" -•\t")
        if len(s) >= 18:
            out.append(s)
    return out


def _title_from_text(text: str, filename: str) -> str:
    lines = [re.sub(r"\s+", " ", ln).strip() for ln in (text or "").splitlines() if ln.strip()]
    skip = re.compile(r"^(page\s*\d+|circular|ref(?:erence)?\.?\s*(no)?|date\s*:)", re.I)
    for ln in lines[:20]:
        if skip.search(ln) or LETTERHEAD_RE.search(ln) or len(ln) < 8:
            continue
        if re.search(r"^(notice|notification|circular)\b", ln, re.I) or re.search(
            r"timetable|time table|document verification|fee payment|examination registration", ln, re.I
        ):
            return ln[:140]
    for ln in lines[:12]:
        if skip.search(ln) or LETTERHEAD_RE.search(ln) or len(ln) < 12:
            continue
        if ln.isupper() and 12 <= len(ln) <= 90:
            return ln[:140]
    for ln in lines[:10]:
        if not skip.search(ln) and not LETTERHEAD_RE.search(ln) and len(ln) >= 12:
            return ln[:140]
    return os.path.splitext(filename)[0].replace("_", " ")[:140]


def classify_notice(text: str) -> str:
    scores = []
    for name, pattern in NOTICE_CATEGORIES:
        scores.append((len(pattern.findall(text)), name))
    scores.sort(reverse=True)
    if scores and scores[0][0] > 0:
        return scores[0][1]
    return "general"


def _year_from_text(text: str) -> int | None:
    years = [int(y) for y in re.findall(r"\b(20\d{2})\b", text)]
    return years[0] if years else None


def _infer_year(month: int, explicit: int | None, notice_year: int | None, today: date) -> tuple[int, bool]:
    if explicit:
        year = explicit + 2000 if explicit < 100 else explicit
        return year, False
    if notice_year:
        return notice_year, True
    year = today.year
    if month < today.month:
        year += 1
    return year, True


def pretty_date(iso: str) -> str:
    dt = datetime.strptime(iso, "%Y-%m-%d")
    return f"{dt.day} {dt.strftime('%B %Y')}"


def _safe_date(year: int, month: int, day: int) -> date | None:
    try:
        return date(year, month, day)
    except ValueError:
        return None


def _month_num(token: str) -> int | None:
    return MONTHS.get(token.lower().rstrip("."))


def _context(text: str, start: int, end: int, window: int = 90) -> str:
    return text[max(0, start - window): min(len(text), end + window)]


def _sentence_context(text: str, start: int, end: int) -> str:
    left = max(text.rfind(".", 0, start), text.rfind("\n", 0, start), text.rfind(";", 0, start))
    rights = [i for i in (text.find(".", end), text.find("\n", end), text.find(";", end)) if i != -1]
    right = min(rights) + 1 if rights else min(len(text), end + 80)
    sent = text[left + 1:right].strip()
    return sent or _context(text, start, end, 70)


def _line_context(text: str, start: int) -> str:
    left = text.rfind("\n", 0, start)
    right = text.find("\n", start)
    return text[left + 1: right if right != -1 else len(text)].strip()


def _classify_date(context: str) -> str:
    scores: dict[str, int] = {}
    for name, pattern in CATEGORY_RULES:
        hits = len(pattern.findall(context))
        if hits:
            scores[name] = hits
    by_date = bool(re.search(r"\b(by|before|last date|on or before|not later than)\b", context, re.I))
    if DEADLINE_HINTS.search(context) or by_date:
        scores["deadline"] = scores.get("deadline", 0) + 2
        if "fee_deadline" in scores:
            return "fee_deadline"
        if "registration_deadline" in scores:
            return "registration_deadline"
        if "document_deadline" in scores:
            return "document_deadline"
        if "assignment_deadline" in scores:
            return "assignment_deadline"
        return "deadline"
    # Prefer the most specific academic meaning over a generic start/end cue.
    for preferred in ("event", "examination", "fee_deadline", "registration_deadline", "document_deadline"):
        if preferred in scores:
            return preferred
    if scores:
        return max(scores, key=lambda k: (scores[k], k != "start_date"))
    return "reference"


def _label_for(category: str, context: str) -> str:
    mapping = {
        "fee_deadline": "Fee payment deadline",
        "registration_deadline": "Registration deadline",
        "assignment_deadline": "Submission deadline",
        "examination": "Examination date",
        "event": "Event date",
        "document_deadline": "Document deadline",
        "deadline": "Deadline",
        "start_date": "Start date",
        "end_date": "End date",
        "reference": "Referenced date",
        "date_range": "Date range",
    }
    snippet = re.sub(r"\s+", " ", context).strip()
    if len(snippet) > 80:
        snippet = snippet[:77] + "..."
    return mapping.get(category, "Important date")


def _page_for_offset(pages: list[dict[str, Any]], plain: str, offset: int) -> int:
    cursor = 0
    for page in pages:
        nxt = cursor + len(page["text"]) + 2
        if offset < nxt:
            return page["page"]
        cursor = nxt
    return pages[-1]["page"] if pages else 1


def extract_dates(pages: list[dict[str, Any]], today: date | None = None) -> list[dict[str, Any]]:
    today = today or date.today()
    pages = [{**p, "text": unwrap_text(p["text"])} for p in pages]
    plain = "\n\n".join(p["text"] for p in pages)
    notice_year = _year_from_text(plain)
    found: list[dict[str, Any]] = []
    occupied: list[tuple[int, int]] = []

    def overlaps(a: int, b: int) -> bool:
        return any(not (b <= s or a >= e) for s, e in occupied)

    def add_item(start: int, end: int, dt: date, end_dt: date | None, raw: str,
                 ambiguous: bool, reasons: list[str], category: str | None = None) -> None:
        if overlaps(start, end):
            return
        occupied.append((start, end))
        ctx = _sentence_context(plain, start, end)
        line = _line_context(plain, start)
        if ISSUED_DATE_RE.match(line) or re.search(r"\bdate:\s*" + re.escape(raw), line, re.I):
            cat = "reference"
            reasons = list(reasons) + ["This looks like the notice issue date, not a student deadline."]
        else:
            cat = category or _classify_date(ctx)
        conf = "high"
        if ambiguous or reasons:
            conf = "low" if ambiguous else "medium"
        elif cat == "reference":
            conf = "medium"
        if cat == "reference" and not ambiguous:
            reasons = [r for r in reasons if "issue date" not in r.lower()]
        found.append({
            "id": str(uuid.uuid4()),
            "date": dt.isoformat(),
            "end_date": end_dt.isoformat() if end_dt else None,
            "raw": raw,
            "label": _label_for(cat, ctx),
            "category": cat,
            "description": re.sub(r"\s+", " ", ctx).strip(),
            "evidence": raw,
            "page": _page_for_offset(pages, plain, start),
            "confidence": conf,
            "needs_verification": bool(ambiguous or (reasons and cat != "reference")),
            "verification_reasons": reasons,
        })

    for pattern in RANGE_PATTERNS:
        for m in pattern.finditer(plain):
            gd = m.groupdict()
            reasons: list[str] = []
            try:
                if gd.get("m1") and gd.get("m2"):
                    m1, m2 = _month_num(gd["m1"]), _month_num(gd["m2"])
                    y1 = int(gd["y1"]) if gd.get("y1") else None
                    y2 = int(gd["y2"]) if gd.get("y2") else y1
                    year1, inf1 = _infer_year(m1, y1, notice_year, today)
                    year2, inf2 = _infer_year(m2, y2, notice_year, today)
                    d1 = _safe_date(year1, m1, int(gd["d1"]))
                    d2 = _safe_date(year2, m2, int(gd["d2"]))
                    if inf1 or inf2:
                        reasons.append("Year was inferred because the notice did not state it clearly.")
                elif gd.get("mon") and gd.get("d1") and gd.get("d2"):
                    mon = _month_num(gd["mon"])
                    y = int(gd["y"]) if gd.get("y") else None
                    year, inferred = _infer_year(mon, y, notice_year, today)
                    d1 = _safe_date(year, mon, int(gd["d1"]))
                    d2 = _safe_date(year, mon, int(gd["d2"]))
                    if inferred:
                        reasons.append("Year was inferred because the notice did not state it clearly.")
                elif gd.get("m1") and gd.get("d1") and gd.get("d2"):
                    m1 = _month_num(gd["m1"])
                    m2 = _month_num(gd["m2"]) if gd.get("m2") else m1
                    y = int(gd["y"]) if gd.get("y") else None
                    year, inferred = _infer_year(m1, y, notice_year, today)
                    d1 = _safe_date(year, m1, int(gd["d1"]))
                    d2 = _safe_date(year, m2, int(gd["d2"]))
                    if inferred:
                        reasons.append("Year was inferred because the notice did not state it clearly.")
                else:
                    continue
            except Exception:
                continue
            if not d1 or not d2:
                reasons.append("The date range could not be parsed cleanly.")
                continue
            if d2 < d1:
                d1, d2 = d2, d1
                reasons.append("Range order looked reversed and was normalised. Please verify.")
            add_item(m.start(), m.end(), d1, d2, m.group(0), bool(reasons), reasons, "date_range")

    for pattern in DATE_PATTERNS:
        for m in pattern.finditer(plain):
            gd = m.groupdict()
            reasons: list[str] = []
            ambiguous = False
            dt = None
            if gd.get("mon") and gd.get("d"):
                mon = _month_num(gd["mon"])
                day = int(gd["d"])
                explicit = int(gd["y"]) if gd.get("y") else None
                year, inferred = _infer_year(mon, explicit, notice_year, today)
                dt = _safe_date(year, mon, day)
                if inferred:
                    ambiguous = True
                    reasons.append("Year is missing in the notice. Please verify against the original.")
            elif gd.get("y") and gd.get("m") and gd.get("d") and "a" not in gd:
                dt = _safe_date(int(gd["y"]), int(gd["m"]), int(gd["d"]))
            elif gd.get("a") and gd.get("b") and gd.get("y"):
                a, b = int(gd["a"]), int(gd["b"])
                y = int(gd["y"])
                y = y + 2000 if y < 100 else y
                # Indian academic notices conventionally use DD/MM.
                dt = _safe_date(y, b, a)
                alt = _safe_date(y, a, b)
                if a <= 12 and b <= 12 and a != b:
                    ambiguous = True
                    reasons.append("Numeric date is ambiguous (DD/MM vs MM/DD). NoticeWise assumed DD/MM. Please verify.")
                if not dt and alt:
                    dt = alt
                    ambiguous = True
                    reasons.append("Day/month order was unclear. Please verify against the original notice.")
            if not dt:
                continue
            add_item(m.start(), m.end(), dt, None, m.group(0), ambiguous, reasons)

    found.sort(key=lambda x: (x["date"], x["page"]))
    deduped: list[dict[str, Any]] = []
    seen: set[tuple] = set()
    for item in found:
        key = (item["date"], item.get("end_date"), item["category"], item["raw"].lower())
        if key in seen:
            continue
        seen.add(key)
        deduped.append(item)
    return deduped


def extract_tasks(pages: list[dict[str, Any]], dates: list[dict[str, Any]]) -> list[dict[str, Any]]:
    tasks: list[dict[str, Any]] = []
    seen: set[str] = set()
    for page in pages:
        page_text = unwrap_text(page["text"])
        chunks = _sentences(page_text)
        for raw in page_text.splitlines():
            line = re.sub(r"\s+", " ", raw).strip(" -•\t")
            if line.startswith(("•", "-", "*")) or re.match(r"^\d+[.)]", line):
                chunks.append(line)
        for chunk in chunks:
            if LETTERHEAD_RE.search(chunk) or ISSUED_DATE_RE.match(chunk):
                continue
            if CONSEQUENCE_ONLY_RE.search(chunk):
                continue
            if re.search(r"\blast date\b", chunk, re.I) and not re.search(r"\b(must|shall|should|required|advised)\b", chunk, re.I):
                continue
            if not re.search(r"\b(must|shall|should|required to|advised to|need to|needs to|have to|mandatory)\b", chunk, re.I):
                continue
            if len(chunk) < 20 or len(chunk) > 260:
                continue
            task_text = _to_imperative(chunk)
            if task_text.lower().endswith(" rs.") or len(task_text) < 16:
                continue
            key = re.sub(r"[^a-z0-9]+", " ", task_text.lower()).strip()
            if key in seen or len(key) < 10:
                continue
            if any(key in prev or prev in key for prev in seen):
                continue
            seen.add(key)
            linked = _link_date(chunk, dates)
            tasks.append({
                "id": str(uuid.uuid4()),
                "text": task_text,
                "source": chunk,
                "page": page["page"],
                "deadline": linked["date"] if linked else None,
                "date_id": linked["id"] if linked else None,
                "completed": False,
            })
    return tasks[:18]


def _to_imperative(sentence: str) -> str:
    s = sentence.strip()
    s = re.sub(r"^after payment,\s*", "", s, flags=re.I)
    s = re.sub(
        r"^(all\s+)?((newly admitted|scholarship)\s+)?(b\.?\s*tech|mca)?\s*(students?|candidates?|applicants?)\s+",
        "",
        s,
        flags=re.I,
    )
    replacements = [
        (r"^(must|shall|should|need to|needs to|have to|has to|are required to|is required to)\s+", ""),
        (r"^(are|is)\s+advised to\s+", ""),
        (r"\bare advised to\s+", ""),
        (r"\bis advised to\s+", ""),
        (r"\bare required to\s+", ""),
        (r"\bis required to\s+", ""),
        (r"^also\s+", ""),
    ]
    for pat, repl in replacements:
        s = re.sub(pat, repl, s, flags=re.I)
    s = s.replace(" their ", " your ").replace(" their.", " your.")
    s = s[0].upper() + s[1:] if s else s
    if not s.endswith("."):
        s += "."
    return s


def _link_date(text: str, dates: list[dict[str, Any]]) -> dict[str, Any] | None:
    for item in dates:
        if item["raw"] and item["raw"] in text:
            return item
        if item["date"] and item["date"] in text:
            return item
    return None


def _required_documents(text: str) -> list[str]:
    docs = []
    seen = set()
    for sent in _sentences(text):
        if DOCUMENT_RE.search(sent) and re.search(r"\b(submit|bring|carry|upload|produce|enclose|attach|required|original)\b", sent, re.I):
            key = sent.lower()
            if key not in seen:
                seen.add(key)
                docs.append(sent)
    return docs[:8]


def summarise(text: str, title: str, dates: list[dict[str, Any]], tasks: list[dict[str, Any]], method: str) -> dict[str, Any]:
    text = unwrap_text(text)
    sents = [s for s in _sentences(text) if not LETTERHEAD_RE.search(s)]
    audience_match = AUDIENCE_RE.search(" ".join(sents[:8]))
    audience = re.sub(r"\s+", " ", audience_match.group(1)).strip() if audience_match else None
    if audience:
        audience = re.sub(r"\s+(are|is|must|shall|should|hereby)\b.*$", "", audience, flags=re.I).strip(" ,.")
    actions = [t["text"] for t in tasks[:6]]
    consequences = [s for s in sents if CONSEQUENCE_RE.search(s)][:4]
    instructions = [s for s in sents if re.search(r"\b(note|instruction|guideline|please|ensure|mandatory)\b", s, re.I)][:5]
    action_dates = [d for d in dates if d["category"] != "reference"]
    key_points = []
    for s in sents:
        score = 0
        if ACTION_RE.search(s):
            score += 2
        if any(d["raw"].replace("\n", " ") in s for d in action_dates):
            score += 3
        if CONSEQUENCE_RE.search(s):
            score += 2
        if score:
            key_points.append((score, s))
    key_points = [s for _, s in sorted(key_points, key=lambda x: -x[0])[:6]]

    about = None
    for s in sents:
        if LETTERHEAD_RE.search(s) or ISSUED_DATE_RE.match(s) or s.lower().startswith("ref"):
            continue
        if s.strip() == title or s.lower().startswith("notice"):
            continue
        if len(s) > 40:
            about = s
            break
    about = about or title

    unclear = []
    if method in {"ocr", "mixed"}:
        unclear.append("Some text was recovered with OCR. Please verify names, numbers and dates against the original notice.")
    if any(d["needs_verification"] for d in action_dates):
        unclear.append("One or more dates are ambiguous or incomplete. Verify them against the original notice before acting.")
    if not action_dates:
        unclear.append("No explicit dates were detected. Check the original notice in case a date uses an unusual format.")

    bullets = []
    bullets.append(f"What this notice is about: {about}")
    if audience:
        bullets.append(f"Who needs to act: {audience}")
    else:
        bullets.append("Who needs to act: The notice does not name a specific student group clearly. Verify the audience on the original.")
    if actions:
        bullets.append("What you need to do: " + " ".join(actions[:3]))
    if action_dates:
        shown = []
        for d in action_dates[:5]:
            label = d["label"]
            when = pretty_date(d["date"]) if not d.get("end_date") else f"{pretty_date(d['date'])} to {pretty_date(d['end_date'])}"
            flag = " (verify)" if d["needs_verification"] else ""
            shown.append(f"{label}: {when}{flag}")
        bullets.append("Important dates: " + "; ".join(shown))
    if consequences:
        bullets.append("Conditions or consequences stated in the notice: " + " ".join(consequences[:2]))

    plain = " ".join(bullets)
    return {
        "title": title,
        "about": about,
        "audience": audience,
        "plain_english": plain,
        "bullets": bullets,
        "key_points": key_points,
        "instructions": instructions,
        "actions": actions,
        "consequences": consequences,
        "documents": _required_documents(text),
        "verify_notes": unclear,
        "tamil": tamil_summary(title, about, audience, actions, action_dates, consequences),
    }


TAMIL_CAT = {
    "fee_deadline": "கட்டணம் செலுத்தும் கடைசி நாள்",
    "registration_deadline": "பதிவு கடைசி நாள்",
    "assignment_deadline": "சமர்ப்பிக்கும் கடைசி நாள்",
    "examination": "தேர்வு நாள்",
    "event": "நிகழ்வு நாள்",
    "document_deadline": "ஆவண கடைசி நாள்",
    "deadline": "கடைசி நாள்",
    "start_date": "தொடக்க நாள்",
    "end_date": "முடிவு நாள்",
    "reference": "குறிப்பிடப்பட்ட நாள்",
    "date_range": "நாள் வரம்பு",
}


def tamil_summary(title: str, about: str, audience: str | None, actions: list[str],
                  dates: list[dict[str, Any]], consequences: list[str]) -> dict[str, Any]:
    bullets = [
        f"இந்த அறிவிப்பின் தலைப்பு: {title}",
        f"அறிவிப்பு எதைப் பற்றியது: {about}",
    ]
    if audience:
        bullets.append(f"யார் நடவடிக்கை எடுக்க வேண்டும்: {audience}")
    else:
        bullets.append("யார் நடவடிக்கை எடுக்க வேண்டும்: அசல் அறிவிப்பில் சரிபார்க்கவும்.")
    if actions:
        bullets.append("செய்ய வேண்டியவை: " + " ".join(actions[:3]))
    if dates:
        bits = []
        for d in dates[:5]:
            label = TAMIL_CAT.get(d["category"], "முக்கிய நாள்")
            when = pretty_date(d["date"]) if not d.get("end_date") else f"{pretty_date(d['date'])} முதல் {pretty_date(d['end_date'])}"
            bits.append(f"{label}: {when}")
        bullets.append("முக்கிய தேதிகள்: " + "; ".join(bits))
    if consequences:
        bullets.append("அறிவிப்பில் உள்ள நிபந்தனைகள்: " + " ".join(consequences[:2]))
    bullets.append("இந்த தமிழ் சுருக்கம் எடுக்கப்பட்ட உண்மைகளின் மொழிபெயர்ப்பு. புதிய தகவல் சேர்க்கப்படவில்லை.")
    return {"plain": " ".join(bullets), "bullets": bullets}


def process_notice(path: str, filename: str, today: date | None = None) -> dict[str, Any]:
    extracted = extract_document(path, filename)
    extracted["pages"] = [{**p, "text": unwrap_text(p["text"])} for p in extracted["pages"]]
    extracted["plain_text"] = "\n\n".join(p["text"] for p in extracted["pages"])
    extracted["text"] = "\n\n".join(f"[Page {p['page']}]\n{p['text']}" for p in extracted["pages"])
    plain = extracted["plain_text"]
    title = _title_from_text(plain, filename)
    dates = extract_dates(extracted["pages"], today=today)
    tasks = extract_tasks(extracted["pages"], dates)
    summary = summarise(plain, title, dates, tasks, extracted["method"])
    # Keep issued/reference dates on the notice, but do not present them as student deadlines.
    return {
        "title": title,
        "category": classify_notice(plain),
        "extraction_method": extracted["method"],
        "pages": extracted["pages"],
        "text": extracted["text"],
        "plain_text": plain,
        "summary": summary,
        "dates": dates,
        "tasks": tasks,
        "file_hash": sha256_file(path),
    }


def _ics_escape(value: str) -> str:
    return (value or "").replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def build_ics(events: list[dict[str, Any]], calendar_name: str = "NoticeWise") -> str:
    now = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//NoticeWise//Academic Notice Assistant//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        f"X-WR-CALNAME:{_ics_escape(calendar_name)}",
    ]
    seen = set()
    for ev in events:
        start = ev["date"].replace("-", "")
        end_src = ev.get("end_date") or ev["date"]
        end_dt = datetime.strptime(end_src, "%Y-%m-%d").date() + timedelta(days=1)
        key = (ev.get("title") or ev.get("label"), ev["date"], ev.get("end_date"))
        if key in seen:
            continue
        seen.add(key)
        uid = ev.get("id") or str(uuid.uuid4())
        title = ev.get("title") or ev.get("label") or "Academic date"
        desc = ev.get("description") or ev.get("evidence") or ""
        lines.extend([
            "BEGIN:VEVENT",
            f"UID:{uid}@noticewise.local",
            f"DTSTAMP:{now}",
            f"DTSTART;VALUE=DATE:{start}",
            f"DTEND;VALUE=DATE:{end_dt.strftime('%Y%m%d')}",
            f"SUMMARY:{_ics_escape(title)}",
            f"DESCRIPTION:{_ics_escape(desc)}",
            f"CATEGORIES:{_ics_escape((ev.get('category') or 'ACADEMIC').upper())}",
            "END:VEVENT",
        ])
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"


def google_calendar_url(event: dict[str, Any]) -> str:
    start = event["date"].replace("-", "")
    end_src = event.get("end_date") or event["date"]
    end_dt = datetime.strptime(end_src, "%Y-%m-%d").date() + timedelta(days=1)
    title = event.get("title") or event.get("label") or "Academic date"
    details = event.get("description") or ""
    from urllib.parse import quote
    return (
        "https://calendar.google.com/calendar/render?action=TEMPLATE"
        f"&text={quote(title)}&dates={start}/{end_dt.strftime('%Y%m%d')}&details={quote(details)}"
    )


def compare_notices(a: dict[str, Any], b: dict[str, Any]) -> dict[str, Any]:
    def date_key(d: dict[str, Any]) -> str:
        return f"{d.get('category')}|{(d.get('label') or '').lower()}"

    a_dates = {date_key(d): d for d in a.get("dates", [])}
    b_dates = {date_key(d): d for d in b.get("dates", [])}
    changed, added, removed = [], [], []
    for key, new in b_dates.items():
        old = a_dates.get(key)
        if not old:
            added.append(new)
        elif old.get("date") != new.get("date") or old.get("end_date") != new.get("end_date"):
            changed.append({"before": old, "after": new})
    for key, old in a_dates.items():
        if key not in b_dates:
            removed.append(old)

    a_tasks = [t["text"] for t in a.get("tasks", [])]
    b_tasks = [t["text"] for t in b.get("tasks", [])]
    task_diff = list(unified_diff(a_tasks, b_tasks, lineterm="", n=0))
    text_ratio = SequenceMatcher(None, a.get("plain_text", ""), b.get("plain_text", "")).ratio()
    return {
        "similarity": round(text_ratio, 3),
        "changed_dates": changed,
        "added_dates": added,
        "removed_dates": removed,
        "task_diff": [ln for ln in task_diff if ln.startswith(("+", "-", "?")) and not ln.startswith(("+++", "---"))],
        "title_changed": a.get("title") != b.get("title"),
    }


def priority_for(date_iso: str, today: date | None = None) -> str:
    today = today or date.today()
    dt = datetime.strptime(date_iso, "%Y-%m-%d").date()
    delta = (dt - today).days
    if delta < 0:
        return "overdue"
    if delta == 0:
        return "today"
    if delta <= 3:
        return "urgent"
    if delta <= 7:
        return "soon"
    return "later"
