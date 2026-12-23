"""
Comprehensive Academic Curriculum Vitae (CV) PDF Generator & Completeness
Analyzer for SHODHSETU (VYASA-n) Supervisors and Faculty Researchers.

Features:
- Collects all latest canonical data from Supervisor profile, extended editor,
  Scopus metrics/publications, Ph.D. supervision, projects, IP, awards, and
  DigitalOcean Spaces profile photograph.
- Never fabricates missing fields or unverified identifiers.
- Supports Unicode / Hindi (Devanagari) via TTF/TTC font registration.
- Generates a multi-page navy-and-gold academic PDF with page headers,
  Page X of N footers, repeated table headers, and clean page breaks.
"""
from __future__ import annotations

from datetime import datetime, timezone
import io
import logging
import os
from pathlib import Path
import re
from typing import Any, Dict, List, Optional, Tuple
from xml.sax.saxutils import escape

from PIL import Image, ImageDraw, ImageOps
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    HRFlowable,
    Image as RLImage,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.storage import StorageError, StorageFileNotFoundError, storage_service
from app.modules.anveshan.document_models import (
    AnveshanSupervisorDocument,
    AnveshanSupervisorDocumentVersion,
    SupervisorDocumentKind,
)
from app.modules.anveshan.document_schemas import (
    SupervisorCvCompletenessOut,
    SupervisorCvCompletenessSectionOut,
)
from app.modules.anveshan.services.public_repository_service import (
    AnveshanPublicRepositoryService,
)
from app.modules.anveshan.services.supervisor_profile_extended_service import (
    SupervisorProfileExtendedService,
)
from app.modules.sama_veda.phd.models.registry import PhdSupervisor

logger = logging.getLogger(__name__)

# Palette: University Navy & Subtle Gold
NAVY = colors.HexColor("#0f2b48")
NAVY_LIGHT = colors.HexColor("#1e3a5f")
GOLD = colors.HexColor("#b4831e")
GOLD_BG = colors.HexColor("#fefce8")
SLATE = colors.HexColor("#475569")
INK = colors.HexColor("#1e293b")
BORDER = colors.HexColor("#cbd5e1")
ROW_TINT = colors.HexColor("#f8fafc")
HEADER_BG = colors.HexColor("#eff6ff")

_FONTS_INITIALIZED = False
_FONT_REGULAR = "Helvetica"
_FONT_BOLD = "Helvetica-Bold"


def _init_unicode_fonts() -> Tuple[str, str]:
    """Register a Unicode + Devanagari capable TTF/TTC font if present."""
    global _FONTS_INITIALIZED, _FONT_REGULAR, _FONT_BOLD
    if _FONTS_INITIALIZED:
        return _FONT_REGULAR, _FONT_BOLD

    _FONTS_INITIALIZED = True
    repo_root = Path(__file__).resolve().parents[4]
    assets_fonts = repo_root / "assets" / "fonts"

    candidates: List[Tuple[str, Optional[str], Optional[int], Optional[int]]] = [
        # Repo bundled fonts (if provided)
        (str(assets_fonts / "NotoSansDevanagari-Regular.ttf"), str(assets_fonts / "NotoSansDevanagari-Bold.ttf"), None, None),
        (str(assets_fonts / "NotoSans-Regular.ttf"), str(assets_fonts / "NotoSans-Bold.ttf"), None, None),
        # Linux / Docker standard paths
        ("/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf", "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf", None, None),
        ("/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf", "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf", None, None),
        ("/usr/share/fonts/truetype/lohit-devanagari/Lohit-Devanagari.ttf", None, None, None),
        ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", None, None),
        # Windows standard paths (Nirmala.ttc supports Latin + Devanagari)
        (r"C:\Windows\Fonts\Nirmala.ttc", r"C:\Windows\Fonts\Nirmala.ttc", 0, 1),
        (r"C:\Windows\Fonts\DejaVuSans.ttf", r"C:\Windows\Fonts\DejaVuSans-Bold.ttf", None, None),
    ]

    for reg_path, bold_path, reg_idx, bold_idx in candidates:
        if not os.path.isfile(reg_path):
            continue
        try:
            if reg_idx is not None:
                pdfmetrics.registerFont(TTFont("CvUnicode", reg_path, subfontIndex=reg_idx))
            else:
                pdfmetrics.registerFont(TTFont("CvUnicode", reg_path))

            if bold_path and os.path.isfile(bold_path):
                if bold_idx is not None:
                    pdfmetrics.registerFont(TTFont("CvUnicode-Bold", bold_path, subfontIndex=bold_idx))
                else:
                    pdfmetrics.registerFont(TTFont("CvUnicode-Bold", bold_path))
            else:
                if reg_idx is not None:
                    pdfmetrics.registerFont(TTFont("CvUnicode-Bold", reg_path, subfontIndex=reg_idx))
                else:
                    pdfmetrics.registerFont(TTFont("CvUnicode-Bold", reg_path))

            pdfmetrics.registerFontFamily(
                "CvUnicode",
                normal="CvUnicode",
                bold="CvUnicode-Bold",
                italic="CvUnicode",
                boldItalic="CvUnicode-Bold",
            )
            _FONT_REGULAR = "CvUnicode"
            _FONT_BOLD = "CvUnicode-Bold"
            return _FONT_REGULAR, _FONT_BOLD
        except Exception as exc:
            logger.debug("Skipping font %s: %s", reg_path, exc)
            continue

    return _FONT_REGULAR, _FONT_BOLD


def _esc(val: Any) -> str:
    return escape(str(val or "").strip())


def _fmt_date(dt: Optional[datetime]) -> str:
    if not dt:
        return "—"
    return dt.strftime("%d %b %Y")


def _fmt_money(amount: Any, currency: Optional[str]) -> str:
    if amount is None:
        return ""
    cur = (currency or "INR").strip()
    try:
        num = float(amount)
        if num.is_integer():
            return f"{cur} {int(num):,}"
        return f"{cur} {num:,.2f}"
    except Exception:
        return f"{cur} {amount}"


class _NumberedCvCanvas(canvas.Canvas):
    """Canvas that adds consistent running header (pages 2+) and Page X of N footer."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        self._cv_name = kwargs.pop("cv_name", "Academic Curriculum Vitae")
        self._gen_date_str = kwargs.pop("gen_date_str", "")
        self._font_reg = kwargs.pop("font_reg", "Helvetica")
        self._font_bold = kwargs.pop("font_bold", "Helvetica-Bold")
        super().__init__(*args, **kwargs)
        self._saved_page_states: List[dict] = []

    def showPage(self) -> None:
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self) -> None:
        total_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self._draw_chrome(total_pages)
            super().showPage()
        super().save()

    def _draw_chrome(self, total_pages: int) -> None:
        page_num = self._pageNumber
        width, height = A4
        margin_x = 16 * mm

        self.saveState()
        # Running header on pages 2..N
        if page_num > 1:
            self.setFont(self._font_bold, 8.2)
            self.setFillColor(NAVY)
            self.drawString(margin_x, height - 11 * mm, self._cv_name[:80])
            self.setFont(self._font_reg, 8.0)
            self.setFillColor(SLATE)
            self.drawRightString(width - margin_x, height - 11 * mm, "Academic Curriculum Vitae")
            self.setStrokeColor(GOLD)
            self.setLineWidth(0.6)
            self.line(margin_x, height - 12.8 * mm, width - margin_x, height - 12.8 * mm)

        # Running footer on every page
        self.setStrokeColor(BORDER)
        self.setLineWidth(0.5)
        self.line(margin_x, 12.5 * mm, width - margin_x, 12.5 * mm)

        self.setFont(self._font_reg, 7.6)
        self.setFillColor(SLATE)
        footer_left = f"SHODHSETU (VYASAᴺ) • Generated on {self._gen_date_str}"
        self.drawString(margin_x, 8.5 * mm, footer_left)
        self.setFont(self._font_bold, 7.6)
        self.setFillColor(NAVY)
        self.drawRightString(width - margin_x, 8.5 * mm, f"Page {page_num} of {total_pages}")
        self.restoreState()


def _load_circular_portrait_bytes(
    db: Session,
    supervisor_id: Any,
) -> Optional[io.BytesIO]:
    """Fetch latest approved profile photo from Spaces and render a clean portrait."""
    photo_doc = db.scalar(
        select(AnveshanSupervisorDocument).where(
            AnveshanSupervisorDocument.supervisor_id == supervisor_id,
            AnveshanSupervisorDocument.document_kind == SupervisorDocumentKind.PROFILE_PHOTO.value,
            AnveshanSupervisorDocument.is_archived.is_(False),
        )
    )
    if not photo_doc or not photo_doc.current_approved_version_id:
        return None
    ver = db.scalar(
        select(AnveshanSupervisorDocumentVersion).where(
            AnveshanSupervisorDocumentVersion.id == photo_doc.current_approved_version_id,
            AnveshanSupervisorDocumentVersion.is_deleted.is_(False),
        )
    )
    if not ver:
        return None
    try:
        raw = storage_service.get_file_bytes(ver.storage_key)
    except (StorageFileNotFoundError, StorageError) as exc:
        logger.warning("Could not load supervisor photo %s: %s", ver.storage_key, exc)
        return None

    try:
        with Image.open(io.BytesIO(raw)) as img:
            img = ImageOps.exif_transpose(img).convert("RGBA")
            size = 320
            fitted = ImageOps.fit(img, (size, size), method=Image.Resampling.LANCZOS, centering=(0.5, 0.35))

            # Rounded-square portrait with subtle gold/navy border
            radius = 28
            mask = Image.new("L", (size, size), 0)
            draw = ImageDraw.Draw(mask)
            draw.rounded_rectangle((0, 0, size - 1, size - 1), radius=radius, fill=255)

            framed = Image.new("RGBA", (size + 12, size + 12), (255, 255, 255, 0))
            border_draw = ImageDraw.Draw(framed)
            border_draw.rounded_rectangle(
                (0, 0, size + 11, size + 11),
                radius=radius + 4,
                fill=(255, 255, 255, 255),
                outline=(180, 131, 30, 255),
                width=4,
            )
            framed.paste(fitted, (6, 6), mask)

            out = io.BytesIO()
            framed.save(out, format="PNG")
            out.seek(0)
            return out
    except Exception as exc:
        logger.warning("Failed to process supervisor portrait: %s", exc)
        return None


def _dedupe_publications(pubs: List[Any]) -> List[Any]:
    """Preserve order while ensuring no duplicate publications by DOI or normalized title+year."""
    seen_doi: set[str] = set()
    seen_title: set[str] = set()
    out: List[Any] = []
    for p in pubs:
        doi_norm = re.sub(r"\s+", "", (getattr(p, "doi", None) or "").lower())
        title_norm = re.sub(r"[^a-z0-9]+", "", (getattr(p, "title", None) or "").lower())
        yr = getattr(p, "publication_year", None) or getattr(p, "year", None) or ""
        if doi_norm:
            if doi_norm in seen_doi:
                continue
            seen_doi.add(doi_norm)
        key = f"{title_norm}:{yr}"
        if title_norm and key in seen_title:
            continue
        if title_norm:
            seen_title.add(key)
        out.append(p)
    return out


def _categorize_publications(pubs: List[Any]) -> Dict[str, List[Any]]:
    """Organize publications into the 6 standard academic categories."""
    cats: Dict[str, List[Any]] = {
        "International Journal Publications": [],
        "National Journal Publications": [],
        "Books": [],
        "Book Chapters": [],
        "Conference Publications": [],
        "Other Academic Publications": [],
    }
    for p in pubs:
        ptype = (getattr(p, "publication_type", None) or getattr(p, "category", None) or "").upper()
        indexing = (getattr(p, "indexing", None) or "").upper()
        source = (getattr(p, "source", None) or "").upper()

        if "BOOK_CHAPTER" in ptype or "CHAPTER" in ptype:
            cats["Book Chapters"].append(p)
        elif ptype == "BOOK" or ptype == "BOOKS":
            cats["Books"].append(p)
        elif "CONFERENCE" in ptype or "PROCEEDING" in ptype:
            cats["Conference Publications"].append(p)
        elif "JOURNAL" in ptype or ptype in ("ARTICLE", "REVIEW", "") or source == "SCOPUS":
            if (
                "INTERNATIONAL" in ptype
                or indexing in ("SCOPUS", "WEB_OF_SCIENCE")
                or source == "SCOPUS"
            ):
                cats["International Journal Publications"].append(p)
            elif "NATIONAL" in ptype or indexing == "UGC_CARE" or "JOURNAL" in ptype:
                cats["National Journal Publications"].append(p)
            else:
                cats["Other Academic Publications"].append(p)
        else:
            cats["Other Academic Publications"].append(p)

    for k in cats:
        cats[k].sort(
            key=lambda x: (getattr(x, "publication_year", None) or getattr(x, "year", None) or 0),
            reverse=True,
        )
    return cats


def _dedupe_scholars(scholars: List[Any]) -> List[Any]:
    """Deduplicate scholars so the same scholar is never counted twice."""
    seen: set[str] = set()
    out: List[Any] = []
    for s in scholars:
        reg = (getattr(s, "registration_number", None) or "").strip().lower()
        name = re.sub(r"\s+", " ", (getattr(s, "scholar_name", None) or "").strip().lower())
        role = (getattr(s, "supervision_role", None) or "").strip().upper()
        key = f"{reg or name}|{role}"
        if key in seen:
            continue
        seen.add(key)
        out.append(s)
    return out


class SupervisorCvGeneratorService:
    """Generates a comprehensive, photo-enabled Academic CV PDF & completeness report."""

    @classmethod
    def get_completeness_summary(
        cls,
        db: Session,
        *,
        supervisor: PhdSupervisor,
    ) -> SupervisorCvCompletenessOut:
        ws = SupervisorProfileExtendedService._build_workspace(db, sup=supervisor)
        pub_prof = AnveshanPublicRepositoryService._build_public_supervisor_profile(
            db,
            sup=supervisor,
            matched_pub=(
                AnveshanPublicRepositoryService._find_supervisor_public_row(db, supervisor.id)
                or AnveshanPublicRepositoryService._get_or_create_public_row(
                    db,
                    target_type=(supervisor.faculty_category or "SUPERVISOR"),
                    target_id=supervisor.id,
                )[0]
            ),
        )
        now = datetime.now(timezone.utc)
        pubs = _dedupe_publications(list(ws.publications or []))
        scholars = _dedupe_scholars(list(ws.scholars or []))

        has_qual = bool(ws.educational_qualifications or ws.academic_qualifications)
        has_exp = bool(ws.teaching_experience or ws.administrative_roles)
        id_count = sum(
            1
            for v in (
                ws.verified_scopus_id or ws.scopus_author_id,
                ws.orcid,
                ws.wos_researcher_id,
                ws.google_scholar_url,
                ws.vidwan_id,
            )
            if v
        )
        ip_count = len(ws.patents) + len(ws.copyrights) + len(ws.consultancies)
        recog_count = len(ws.awards) + len(ws.fellowships) + len(ws.memberships)

        sections = [
            SupervisorCvCompletenessSectionOut(
                key="photo",
                label="Profile Photograph",
                available=ws.has_photo,
                status_text="Available" if ws.has_photo else "Missing",
                guidance=None if ws.has_photo else "Upload a profile photograph in the Documents section for a photo-enabled CV.",
            ),
            SupervisorCvCompletenessSectionOut(
                key="qualifications",
                label="Academic Qualifications",
                available=has_qual,
                count=len(ws.educational_qualifications),
                status_text=f"{len(ws.educational_qualifications)} record(s)" if ws.educational_qualifications else ("Available" if has_qual else "Missing"),
                guidance=None if has_qual else "Add your degrees and academic qualifications in the Profile Editor.",
            ),
            SupervisorCvCompletenessSectionOut(
                key="experience",
                label="Teaching & Administrative Experience",
                available=has_exp,
                count=len(ws.teaching_experience) + len(ws.administrative_roles),
                status_text=f"{len(ws.teaching_experience) + len(ws.administrative_roles)} record(s)" if has_exp else "Missing",
                guidance=None if has_exp else "Add teaching experience or administrative roles in the Profile Editor.",
            ),
            SupervisorCvCompletenessSectionOut(
                key="research_areas",
                label="Research Specialization & Bio",
                available=bool(ws.public_bio or ws.primary_research_area or ws.research_areas or ws.research_interests),
                status_text="Available" if (ws.public_bio or ws.primary_research_area or ws.research_areas or ws.research_interests) else "Missing",
                guidance=None if (ws.public_bio or ws.primary_research_area) else "Add your academic biography and research specialization.",
            ),
            SupervisorCvCompletenessSectionOut(
                key="identifiers",
                label="Research Identifiers (ORCID / Scopus / WoS)",
                available=id_count > 0,
                count=id_count,
                status_text=f"{id_count} linked" if id_count > 0 else "Missing",
                guidance=None if id_count > 0 else "Link your ORCID, Scopus Author ID, or Google Scholar profile.",
            ),
            SupervisorCvCompletenessSectionOut(
                key="publications",
                label="Publications",
                available=len(pubs) > 0,
                count=len(pubs),
                status_text=f"{len(pubs)} record(s)",
                guidance=None if len(pubs) > 0 else "Add manual publications or sync verified Scopus publications.",
            ),
            SupervisorCvCompletenessSectionOut(
                key="projects",
                label="Research Projects & Grants",
                available=len(ws.projects) > 0,
                count=len(ws.projects),
                status_text=f"{len(ws.projects)} record(s)",
                guidance=None if len(ws.projects) > 0 else "Record sponsored research projects or grants if applicable.",
            ),
            SupervisorCvCompletenessSectionOut(
                key="ip_consultancy",
                label="Patents, Copyrights & Consultancy",
                available=ip_count > 0,
                count=ip_count,
                status_text=f"{ip_count} record(s)",
                guidance=None if ip_count > 0 else "Add patents, copyrights, or consultancy engagements if applicable.",
            ),
            SupervisorCvCompletenessSectionOut(
                key="supervision",
                label="Ph.D. Supervision",
                available=len(scholars) > 0,
                count=len(scholars),
                status_text=f"{len(scholars)} scholar(s)",
                guidance=None if len(scholars) > 0 else "Link canonical Ph.D. scholars or add historical supervision records.",
            ),
            SupervisorCvCompletenessSectionOut(
                key="awards",
                label="Awards, Fellowships & Memberships",
                available=recog_count > 0,
                count=recog_count,
                status_text=f"{recog_count} record(s)",
                guidance=None if recog_count > 0 else "Add academic awards, fellowships, or professional memberships.",
            ),
            SupervisorCvCompletenessSectionOut(
                key="talks",
                label="Invited Talks & Lectures",
                available=len(ws.talks) > 0,
                count=len(ws.talks),
                status_text=f"{len(ws.talks)} record(s)",
                guidance=None if len(ws.talks) > 0 else "Add invited talks or academic lectures delivered at conferences or institutions.",
            ),
        ]

        avail_count = sum(1 for s in sections if s.available)
        total_count = len(sections)
        pct = int(round((avail_count / total_count) * 100)) if total_count else 0
        guidance = [s.guidance for s in sections if s.guidance]

        return SupervisorCvCompletenessOut(
            supervisor_id=supervisor.id,
            supervisor_name=ws.full_name,
            generated_at=now,
            data_coverage_date=now.strftime("%d %B %Y"),
            has_existing_cv=bool(ws.has_cv),
            current_cv_filename=ws.cv_filename,
            current_cv_version_number=ws.cv_version_number,
            current_cv_updated_at=ws.cv_last_updated_at,
            completeness_percentage=pct,
            available_sections_count=avail_count,
            total_sections_count=total_count,
            sections=sections,
            missing_guidance=guidance,
        )

    @classmethod
    def generate_cv_pdf_bytes(
        cls,
        db: Session,
        *,
        supervisor: PhdSupervisor,
        include_private_contact: bool = False,
        include_photo: Optional[bool] = None,
    ) -> bytes:
        font_reg, font_bold = _init_unicode_fonts()
        ws = SupervisorProfileExtendedService._build_workspace(db, sup=supervisor)
        pub_prof = AnveshanPublicRepositoryService._build_public_supervisor_profile(
            db,
            sup=supervisor,
            matched_pub=(
                AnveshanPublicRepositoryService._find_supervisor_public_row(db, supervisor.id)
                or AnveshanPublicRepositoryService._get_or_create_public_row(
                    db,
                    target_type=(supervisor.faculty_category or "SUPERVISOR"),
                    target_id=supervisor.id,
                )[0]
            ),
        )

        now = datetime.now(timezone.utc)
        gen_date_str = now.strftime("%d %B %Y")
        gen_ts_str = now.strftime("%d %b %Y, %H:%M UTC")

        should_load_photo = (
            include_photo
            if include_photo is not None
            else (True if include_private_contact else bool(pub_prof.photo_url))
        )
        portrait_io = _load_circular_portrait_bytes(db, supervisor.id) if should_load_photo else None

        buf = io.BytesIO()
        doc = SimpleDocTemplate(
            buf,
            pagesize=A4,
            leftMargin=16 * mm,
            rightMargin=16 * mm,
            topMargin=17 * mm,
            bottomMargin=17 * mm,
            title=f"{ws.full_name} - Academic Curriculum Vitae",
            author=ws.full_name,
        )

        styles = getSampleStyleSheet()
        s_name = ParagraphStyle(
            "CvName",
            parent=styles["Heading1"],
            fontName=font_bold,
            fontSize=17.5,
            leading=21.5,
            textColor=NAVY,
            spaceAfter=2,
        )
        s_role = ParagraphStyle(
            "CvRole",
            parent=styles["Normal"],
            fontName=font_bold,
            fontSize=9.6,
            leading=13.5,
            textColor=NAVY_LIGHT,
            spaceAfter=2,
        )
        s_meta = ParagraphStyle(
            "CvMeta",
            parent=styles["Normal"],
            fontName=font_reg,
            fontSize=8.6,
            leading=12,
            textColor=SLATE,
            spaceAfter=2,
        )
        s_sec = ParagraphStyle(
            "CvSection",
            parent=styles["Heading2"],
            fontName=font_bold,
            fontSize=11,
            leading=14,
            textColor=NAVY,
            spaceBefore=9,
            spaceAfter=3,
            keepWithNext=True,
        )
        s_subsec = ParagraphStyle(
            "CvSubSection",
            parent=styles["Normal"],
            fontName=font_bold,
            fontSize=9.4,
            leading=13,
            textColor=NAVY_LIGHT,
            spaceBefore=5,
            spaceAfter=2,
            keepWithNext=True,
        )
        s_body = ParagraphStyle(
            "CvBody",
            parent=styles["Normal"],
            fontName=font_reg,
            fontSize=9.0,
            leading=13,
            textColor=INK,
            spaceAfter=3,
        )
        s_small = ParagraphStyle(
            "CvSmall",
            parent=styles["Normal"],
            fontName=font_reg,
            fontSize=8.2,
            leading=11.5,
            textColor=SLATE,
            spaceAfter=2.5,
        )
        s_tbl_hdr = ParagraphStyle(
            "CvTblHdr",
            parent=styles["Normal"],
            fontName=font_bold,
            fontSize=8.3,
            leading=11,
            textColor=NAVY,
        )
        s_tbl_cell = ParagraphStyle(
            "CvTblCell",
            parent=styles["Normal"],
            fontName=font_reg,
            fontSize=8.2,
            leading=11,
            textColor=INK,
        )

        story: List[Any] = []

        def add_section_heading(title_text: str) -> None:
            story.append(
                KeepTogether(
                    [
                        Paragraph(_esc(title_text.upper()), s_sec),
                        HRFlowable(width="100%", thickness=0.9, color=GOLD, spaceBefore=0, spaceAfter=4),
                    ]
                )
            )

        # 1. Professional Header & Photograph
        affiliation = getattr(supervisor, "affiliation_name", None) or pub_prof.campus_or_college
        header_lines: List[Any] = [Paragraph(_esc(ws.full_name), s_name)]
        subj_display = (
            ", ".join(ws.subject_names)
            if getattr(ws, "subject_names", None)
            else ws.subject_name
        )
        role_parts = [p for p in (ws.designation, subj_display) if p]
        if role_parts:
            header_lines.append(Paragraph(_esc(" • ".join(role_parts)), s_role))
        inst_parts = [p for p in (ws.research_centre_name, affiliation) if p]
        if inst_parts:
            header_lines.append(Paragraph(_esc(" | ".join(inst_parts)), s_meta))

        contact_parts: List[str] = []
        if ws.email:
            contact_parts.append(f"Email: {ws.email}")
        if include_private_contact:
            if ws.phone:
                contact_parts.append(f"Phone: {ws.phone}")
            if ws.employee_or_faculty_code:
                contact_parts.append(f"Faculty Code: {ws.employee_or_faculty_code}")
        if contact_parts:
            header_lines.append(Paragraph(_esc("  •  ".join(contact_parts)), s_meta))

        if portrait_io is not None:
            img_flow = RLImage(portrait_io, width=26 * mm, height=26 * mm)
            hdr_tbl = Table(
                [[header_lines, img_flow]],
                colWidths=[148 * mm, 30 * mm],
            )
            hdr_tbl.setStyle(
                TableStyle(
                    [
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("ALIGN", (1, 0), (1, 0), "RIGHT"),
                        ("LEFTPADDING", (0, 0), (-1, -1), 0),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                        ("TOPPADDING", (0, 0), (-1, -1), 0),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                    ]
                )
            )
            story.append(hdr_tbl)
        else:
            for item in header_lines:
                story.append(item)

        story.append(Spacer(1, 3))
        banner_tbl = Table(
            [
                [
                    Paragraph(
                        f"<b>CURRICULUM VITAE</b> &nbsp;|&nbsp; Generated: {_esc(gen_ts_str)} "
                        f"&nbsp;|&nbsp; Data Coverage: Portal records as of {_esc(gen_date_str)}",
                        ParagraphStyle(
                            "CvBanner",
                            parent=s_small,
                            fontName=font_reg,
                            fontSize=8.0,
                            textColor=NAVY,
                        ),
                    )
                ]
            ],
            colWidths=[178 * mm],
        )
        banner_tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), HEADER_BG),
                    ("LINEABOVE", (0, 0), (-1, 0), 1.4, NAVY),
                    ("LINEBELOW", (0, -1), (-1, -1), 1.0, GOLD),
                    ("LEFTPADDING", (0, 0), (-1, -1), 7),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(banner_tbl)
        story.append(Spacer(1, 4))

        # 2. Professional Summary
        if ws.public_bio:
            add_section_heading("Professional Summary")
            story.append(Paragraph(_esc(ws.public_bio), s_body))

        # 3. Academic Qualifications
        if ws.educational_qualifications or ws.academic_qualifications:
            add_section_heading("Academic Qualifications")
            if ws.educational_qualifications:
                quals = sorted(
                    ws.educational_qualifications,
                    key=lambda x: x.passing_year or 0,
                    reverse=True,
                )
                rows = [
                    [
                        Paragraph("Degree", s_tbl_hdr),
                        Paragraph("Specialization", s_tbl_hdr),
                        Paragraph("Institution / University", s_tbl_hdr),
                        Paragraph("Year", s_tbl_hdr),
                    ]
                ]
                for q in quals:
                    deg_txt = _esc(q.degree)
                    if q.details:
                        deg_txt += f"<br/><font size='7.5' color='#475569'>{_esc(q.details)}</font>"
                    rows.append(
                        [
                            Paragraph(deg_txt, s_tbl_cell),
                            Paragraph(_esc(q.specialization or "—"), s_tbl_cell),
                            Paragraph(_esc(q.institution), s_tbl_cell),
                            Paragraph(_esc(q.passing_year), s_tbl_cell),
                        ]
                    )
                t = Table(rows, colWidths=[42 * mm, 44 * mm, 74 * mm, 18 * mm], repeatRows=1)
                t.setStyle(
                    TableStyle(
                        [
                            ("BACKGROUND", (0, 0), (-1, 0), HEADER_BG),
                            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, ROW_TINT]),
                            ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
                            ("VALIGN", (0, 0), (-1, -1), "TOP"),
                            ("LEFTPADDING", (0, 0), (-1, -1), 5),
                            ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                            ("TOPPADDING", (0, 0), (-1, -1), 3.5),
                            ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
                        ]
                    )
                )
                story.append(t)
            elif ws.academic_qualifications:
                story.append(Paragraph(_esc(ws.academic_qualifications), s_body))

        # 4. Academic & Professional Experience
        if ws.teaching_experience or ws.administrative_roles:
            add_section_heading("Academic & Professional Experience")
            if ws.teaching_experience:
                story.append(Paragraph("Teaching &amp; Research Experience", s_subsec))
                exps = sorted(ws.teaching_experience, key=lambda x: x.start_year or 0, reverse=True)
                for item in exps:
                    period = f"{item.start_year} – {'Present' if item.is_current else (item.end_year or 'Present')}"
                    dept = f", {_esc(item.department)}" if item.department else ""
                    line = f"<b>{_esc(item.designation)}</b> — {_esc(item.institution)}{dept} ({_esc(period)})"
                    if item.description:
                        line += f"<br/><font size='8' color='#475569'>{_esc(item.description)}</font>"
                    story.append(Paragraph(line, s_body))

            if ws.administrative_roles:
                story.append(Paragraph("Administrative &amp; Institutional Responsibilities", s_subsec))
                roles = sorted(ws.administrative_roles, key=lambda x: x.start_year or 0, reverse=True)
                for r in roles:
                    period = f"{r.start_year} – {'Present' if r.is_current else (r.end_year or 'Present')}"
                    line = f"<b>{_esc(r.role)}</b> — {_esc(r.institution)} ({_esc(period)})"
                    if r.description:
                        line += f"<br/><font size='8' color='#475569'>{_esc(r.description)}</font>"
                    story.append(Paragraph(line, s_body))

        # 5. Research Specialization & Interests
        if (
            ws.primary_research_area
            or ws.research_areas
            or ws.research_expertise
            or ws.research_interests
            or ws.research_keywords
        ):
            add_section_heading("Research Specialization & Interests")
            if ws.primary_research_area:
                story.append(Paragraph(f"<b>Primary Specialization:</b> {_esc(ws.primary_research_area)}", s_body))
            if ws.research_areas:
                story.append(Paragraph(f"<b>Research Areas:</b> {_esc(', '.join(ws.research_areas))}", s_body))
            if ws.research_expertise:
                story.append(Paragraph(f"<b>Expertise:</b> {_esc(ws.research_expertise)}", s_body))
            if ws.research_interests:
                story.append(Paragraph(f"<b>Research Interests:</b> {_esc(ws.research_interests)}", s_body))
            if ws.research_keywords:
                story.append(Paragraph(f"<b>Keywords:</b> {_esc(', '.join(ws.research_keywords))}", s_body))

        # 6. Research Identifiers
        id_rows: List[List[Any]] = []
        if ws.verified_scopus_id:
            sc_url = pub_prof.scopus_profile_url or f"https://www.scopus.com/authid/detail.uri?authorId={ws.verified_scopus_id}"
            id_rows.append([
                Paragraph("Scopus Author ID (Verified)", s_tbl_hdr),
                Paragraph(f"{_esc(ws.verified_scopus_id)} &nbsp;({_esc(sc_url)})", s_tbl_cell),
            ])
        elif ws.scopus_author_id:
            id_rows.append([
                Paragraph("Scopus Author ID", s_tbl_hdr),
                Paragraph(_esc(ws.scopus_author_id), s_tbl_cell),
            ])
        if ws.orcid:
            id_rows.append([
                Paragraph("ORCID", s_tbl_hdr),
                Paragraph(f"{_esc(ws.orcid)} &nbsp;(https://orcid.org/{_esc(ws.orcid)})", s_tbl_cell),
            ])
        if ws.wos_researcher_id:
            id_rows.append([
                Paragraph("Web of Science ResearcherID", s_tbl_hdr),
                Paragraph(_esc(ws.wos_researcher_id), s_tbl_cell),
            ])
        if ws.google_scholar_url:
            id_rows.append([
                Paragraph("Google Scholar Profile", s_tbl_hdr),
                Paragraph(_esc(ws.google_scholar_url), s_tbl_cell),
            ])
        if ws.vidwan_id:
            v_disp = f"{ws.vidwan_id} ({ws.vidwan_url})" if ws.vidwan_url else ws.vidwan_id
            id_rows.append([
                Paragraph("VIDWAN Profile", s_tbl_hdr),
                Paragraph(_esc(v_disp), s_tbl_cell),
            ])
        if id_rows:
            add_section_heading("Research Identifiers")
            id_tbl = Table(id_rows, colWidths=[52 * mm, 126 * mm])
            id_tbl.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (0, -1), ROW_TINT),
                        ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("LEFTPADDING", (0, 0), (-1, -1), 5),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                        ("TOPPADDING", (0, 0), (-1, -1), 3.5),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
                    ]
                )
            )
            story.append(id_tbl)

        # 7. Research Metrics & Citation Impact
        gs_metrics = pub_prof.google_scholar_metrics
        has_scopus_metrics = bool(
            pub_prof.scopus_verified
            or pub_prof.total_all_publications
            or pub_prof.total_citations is not None
            or pub_prof.h_index is not None
        )
        if has_scopus_metrics or gs_metrics is not None:
            add_section_heading("Research Metrics & Citation Impact")
        if has_scopus_metrics:
            metric_rows: List[List[Any]] = [
                [
                    Paragraph("Total Publications", s_tbl_hdr),
                    Paragraph(str(pub_prof.total_all_publications if pub_prof.total_all_publications is not None else "—"), s_tbl_cell),
                    Paragraph("Scopus-Indexed Publications", s_tbl_hdr),
                    Paragraph(str(pub_prof.scopus_indexed_publications if pub_prof.scopus_indexed_publications is not None else "—"), s_tbl_cell),
                ],
                [
                    Paragraph("Total Citations", s_tbl_hdr),
                    Paragraph(str(pub_prof.total_citations if pub_prof.total_citations is not None else "—"), s_tbl_cell),
                    Paragraph("h-index", s_tbl_hdr),
                    Paragraph(str(pub_prof.h_index if pub_prof.h_index is not None else "—"), s_tbl_cell),
                ],
            ]
            mt = Table(metric_rows, colWidths=[46 * mm, 43 * mm, 50 * mm, 39 * mm])
            mt.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (0, -1), ROW_TINT),
                        ("BACKGROUND", (2, 0), (2, -1), ROW_TINT),
                        ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
                        ("LEFTPADDING", (0, 0), (-1, -1), 5),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                        ("TOPPADDING", (0, 0), (-1, -1), 3.5),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
                    ]
                )
            )
            story.append(mt)
            sync_note_parts: List[str] = []
            if pub_prof.scopus_verified:
                sync_note_parts.append("Metric Source: Scopus / Portal Canonical Repository")
            else:
                sync_note_parts.append("Metric Source: Portal Canonical Repository")
            if pub_prof.last_scopus_sync_at:
                sync_note_parts.append(f"Last Synchronized: {_fmt_date(pub_prof.last_scopus_sync_at)}")
            story.append(Spacer(1, 2))
            story.append(Paragraph(_esc(" • ".join(sync_note_parts)), s_small))

            if pub_prof.yearly_trends:
                trend_items = sorted(pub_prof.yearly_trends, key=lambda y: y.year, reverse=True)[:10]
                t_hdr = [Paragraph("Year", s_tbl_hdr)] + [Paragraph(str(y.year), s_tbl_hdr) for y in trend_items]
                t_pub = [Paragraph("Pubs", s_tbl_hdr)] + [
                    Paragraph(str(y.publications if y.publications is not None else "—"), s_tbl_cell)
                    for y in trend_items
                ]
                t_cit = [Paragraph("Citations", s_tbl_hdr)] + [
                    Paragraph(str(y.citations if y.citations is not None else "—"), s_tbl_cell)
                    for y in trend_items
                ]
                col_w = [24 * mm] + [(154 / max(1, len(trend_items))) * mm] * len(trend_items)
                trend_tbl = Table([t_hdr, t_pub, t_cit], colWidths=col_w)
                trend_tbl.setStyle(
                    TableStyle(
                        [
                            ("BACKGROUND", (0, 0), (-1, 0), HEADER_BG),
                            ("BACKGROUND", (0, 1), (0, -1), ROW_TINT),
                            ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
                            ("LEFTPADDING", (0, 0), (-1, -1), 3),
                            ("RIGHTPADDING", (0, 0), (-1, -1), 3),
                            ("TOPPADDING", (0, 0), (-1, -1), 2.5),
                            ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
                        ]
                    )
                )
                story.append(Spacer(1, 2))
                story.append(trend_tbl)

        if gs_metrics is not None:
            def _gs_val(val: Optional[int]) -> str:
                return str(val) if val is not None else "—"

            story.append(Spacer(1, 4))
            story.append(Paragraph("Google Scholar Metrics", s_subsec))
            gs_rows: List[List[Any]] = [
                [
                    Paragraph("Google Scholar H-index", s_tbl_hdr),
                    Paragraph(_gs_val(gs_metrics.h_index_all), s_tbl_cell),
                    Paragraph("Google Scholar H-index (Since 2021)", s_tbl_hdr),
                    Paragraph(_gs_val(gs_metrics.h_index_since_2021), s_tbl_cell),
                ],
                [
                    Paragraph("Total Citations (All)", s_tbl_hdr),
                    Paragraph(_gs_val(gs_metrics.citations_all), s_tbl_cell),
                    Paragraph("Total Citations (Since 2021)", s_tbl_hdr),
                    Paragraph(_gs_val(gs_metrics.citations_since_2021), s_tbl_cell),
                ],
                [
                    Paragraph("i10-index (All)", s_tbl_hdr),
                    Paragraph(_gs_val(gs_metrics.i10_index_all), s_tbl_cell),
                    Paragraph("i10-index (Since 2021)", s_tbl_hdr),
                    Paragraph(_gs_val(gs_metrics.i10_index_since_2021), s_tbl_cell),
                ],
            ]
            gt = Table(gs_rows, colWidths=[50 * mm, 39 * mm, 54 * mm, 35 * mm])
            gt.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (0, -1), ROW_TINT),
                        ("BACKGROUND", (2, 0), (2, -1), ROW_TINT),
                        ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
                        ("LEFTPADDING", (0, 0), (-1, -1), 5),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                        ("TOPPADDING", (0, 0), (-1, -1), 3.5),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
                    ]
                )
            )
            story.append(gt)
            ret_label = (
                "Automatically Fetched"
                if gs_metrics.retrieval_method == "AUTOMATICALLY_FETCHED"
                else "Self-Reported"
            )
            story.append(Spacer(1, 2))
            story.append(
                Paragraph(
                    _esc(
                        f"Source: Google Scholar ({ret_label}) • Last Updated: {_fmt_date(gs_metrics.fetched_at)}"
                    ),
                    s_small,
                )
            )

        # 8-10. Publications (6 categories, deduplicated, reverse chronological, no truncation)
        all_pubs = _dedupe_publications(list(ws.publications or []))
        if all_pubs:
            pub_cats = _categorize_publications(all_pubs)
            journal_cats = ["International Journal Publications", "National Journal Publications"]
            book_cats = ["Books", "Book Chapters"]
            conf_cats = ["Conference Publications", "Other Academic Publications"]

            def _render_pub_list(items: List[Any]) -> None:
                for idx, p in enumerate(items, start=1):
                    title = _esc(p.title)
                    authors = _esc(getattr(p, "authors", None) or "")
                    venue = _esc(getattr(p, "venue_name", None) or getattr(p, "source_title", None) or "")
                    publisher = _esc(getattr(p, "publisher", None) or "")
                    yr = getattr(p, "publication_year", None) or getattr(p, "year", None)
                    vol = getattr(p, "volume", None)
                    issue = getattr(p, "issue", None)
                    pages = getattr(p, "page_numbers", None)
                    doi = getattr(p, "doi", None)
                    issn = getattr(p, "issn_isbn", None)
                    indexing = getattr(p, "indexing", None)
                    url = getattr(p, "publication_url", None) or getattr(p, "external_url", None)

                    parts: List[str] = [f"<b>{idx}. {title}</b>"]
                    if authors:
                        parts.append(f"{authors}.")
                    venue_bits: List[str] = []
                    if venue:
                        venue_bits.append(f"<i>{venue}</i>")
                    if publisher:
                        venue_bits.append(publisher)
                    if yr:
                        venue_bits.append(f"({yr})")
                    if vol:
                        vi = f"Vol. {_esc(vol)}"
                        if issue:
                            vi += f"({_esc(issue)})"
                        venue_bits.append(vi)
                    if pages:
                        venue_bits.append(f"pp. {_esc(pages)}")
                    if venue_bits:
                        parts.append(", ".join(venue_bits) + ".")

                    meta_bits: List[str] = []
                    if indexing and indexing != "OTHER":
                        meta_bits.append(f"Indexed: {_esc(indexing)}")
                    if doi:
                        meta_bits.append(f"DOI: {_esc(doi)}")
                    if issn:
                        meta_bits.append(f"ISSN/ISBN: {_esc(issn)}")
                    if url:
                        meta_bits.append(f"URL: {_esc(url)}")
                    if meta_bits:
                        parts.append(f"<font size='7.8' color='#475569'>[{' | '.join(meta_bits)}]</font>")

                    story.append(Paragraph(" ".join(parts), s_body))

            if any(pub_cats[c] for c in journal_cats):
                add_section_heading("Journal Publications")
                for c in journal_cats:
                    if pub_cats[c]:
                        story.append(Paragraph(f"{_esc(c)} ({len(pub_cats[c])})", s_subsec))
                        _render_pub_list(pub_cats[c])

            if any(pub_cats[c] for c in book_cats):
                add_section_heading("Books and Book Chapters")
                for c in book_cats:
                    if pub_cats[c]:
                        story.append(Paragraph(f"{_esc(c)} ({len(pub_cats[c])})", s_subsec))
                        _render_pub_list(pub_cats[c])

            if any(pub_cats[c] for c in conf_cats):
                add_section_heading("Conference & Other Academic Publications")
                for c in conf_cats:
                    if pub_cats[c]:
                        story.append(Paragraph(f"{_esc(c)} ({len(pub_cats[c])})", s_subsec))
                        _render_pub_list(pub_cats[c])

        # 11. Research Projects & Grants
        if ws.projects:
            add_section_heading("Research Projects & Grants")
            projects_sorted = sorted(
                ws.projects,
                key=lambda pr: (pr.start_date.year if pr.start_date else 0),
                reverse=True,
            )
            p_rows: List[List[Any]] = [
                [
                    Paragraph("Project Title", s_tbl_hdr),
                    Paragraph("Funding Agency", s_tbl_hdr),
                    Paragraph("Role", s_tbl_hdr),
                    Paragraph("Duration / Year", s_tbl_hdr),
                    Paragraph("Grant &amp; Status", s_tbl_hdr),
                ]
            ]
            for pr in projects_sorted:
                dur = pr.duration or (
                    f"{pr.start_date.year} – {pr.end_date.year if pr.end_date else 'Present'}"
                    if pr.start_date
                    else "—"
                )
                amt = _fmt_money(pr.sanctioned_amount, pr.currency)
                gs = f"{amt}<br/>{_esc(pr.status)}" if amt else _esc(pr.status)
                t_txt = _esc(pr.title)
                if pr.description:
                    t_txt += f"<br/><font size='7.4' color='#475569'>{_esc(pr.description)}</font>"
                p_rows.append(
                    [
                        Paragraph(t_txt, s_tbl_cell),
                        Paragraph(_esc(pr.funding_agency), s_tbl_cell),
                        Paragraph(_esc(pr.role.replace("_", " ").title()), s_tbl_cell),
                        Paragraph(_esc(dur), s_tbl_cell),
                        Paragraph(gs, s_tbl_cell),
                    ]
                )
            pt = Table(p_rows, colWidths=[58 * mm, 38 * mm, 26 * mm, 28 * mm, 28 * mm], repeatRows=1)
            pt.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), HEADER_BG),
                        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, ROW_TINT]),
                        ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("LEFTPADDING", (0, 0), (-1, -1), 4),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                        ("TOPPADDING", (0, 0), (-1, -1), 3.5),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
                    ]
                )
            )
            story.append(pt)

        # 12. Patents and Copyrights
        if ws.patents or ws.copyrights:
            add_section_heading("Patents and Copyrights")
            if ws.patents:
                story.append(Paragraph("Patents", s_subsec))
                for idx, pat in enumerate(ws.patents, start=1):
                    bits = [f"<b>{idx}. {_esc(pat.title)}</b>"]
                    if pat.patent_number:
                        bits.append(f"App/Patent No.: {_esc(pat.patent_number)}")
                    if pat.current_status:
                        bits.append(f"Status: {_esc(pat.current_status)}")
                    if pat.grant_date:
                        bits.append(f"Granted: {_fmt_date(pat.grant_date)}")
                    elif pat.filing_date:
                        bits.append(f"Filed: {_fmt_date(pat.filing_date)}")
                    if pat.country:
                        bits.append(f"Jurisdiction: {_esc(pat.country)}")
                    if pat.inventors:
                        bits.append(f"Inventors: {_esc(pat.inventors)}")
                    story.append(Paragraph(" • ".join(bits), s_body))
            if ws.copyrights:
                story.append(Paragraph("Copyrights", s_subsec))
                for idx, cp in enumerate(ws.copyrights, start=1):
                    bits = [f"<b>{idx}. {_esc(cp.title)}</b>"]
                    if cp.registration_number:
                        bits.append(f"Reg. No.: {_esc(cp.registration_number)}")
                    if cp.category:
                        bits.append(f"Category: {_esc(cp.category)}")
                    if cp.registration_date:
                        bits.append(f"Registered: {_fmt_date(cp.registration_date)}")
                    if cp.description:
                        bits.append(_esc(cp.description))
                    story.append(Paragraph(" • ".join(bits), s_body))

        # 13. Consultancy
        if ws.consultancies:
            add_section_heading("Consultancy")
            for idx, con in enumerate(ws.consultancies, start=1):
                bits = [
                    f"<b>{idx}. {_esc(con.title)}</b>",
                    f"Organization: {_esc(con.organization)}",
                    f"Role: {_esc(con.supervisor_role)}",
                ]
                if con.duration:
                    bits.append(f"Duration: {_esc(con.duration)}")
                amt = _fmt_money(con.amount, con.currency)
                if amt:
                    bits.append(f"Amount: {_esc(amt)}")
                if con.description:
                    bits.append(_esc(con.description))
                story.append(Paragraph(" • ".join(bits), s_body))

        # 14. Ph.D. Supervision (separated & deduplicated)
        scholars = _dedupe_scholars(list(ws.scholars or []))
        if scholars:
            add_section_heading("Ph.D. Supervision")
            awarded = [s for s in scholars if s.status_group == "DEGREE_AWARDED" and s.supervision_role != "CO_SUPERVISOR"]
            submitted = [s for s in scholars if s.status_group == "THESIS_SUBMITTED" and s.supervision_role != "CO_SUPERVISOR"]
            pursuing = [s for s in scholars if s.status_group == "CURRENTLY_ENROLLED" and s.supervision_role != "CO_SUPERVISOR"]
            co_sup = [s for s in scholars if s.supervision_role == "CO_SUPERVISOR"]
            completed_total = sum(1 for s in scholars if s.completion_status == "COMPLETE")

            story.append(
                Paragraph(
                    f"Total Unique Scholars: <b>{len(scholars)}</b> &nbsp;|&nbsp; "
                    f"Completed Supervision: <b>{completed_total}</b> &nbsp;|&nbsp; "
                    f"Ongoing: <b>{len(scholars) - completed_total}</b>",
                    s_small,
                )
            )

            def _render_scholar_group(label: str, items: List[Any]) -> None:
                if not items:
                    return
                story.append(Paragraph(f"{_esc(label)} ({len(items)})", s_subsec))
                for idx, s in enumerate(items, start=1):
                    reg_yr = s.registration_date.year if s.registration_date else None
                    comp_yr = s.completion_year or (
                        s.degree_award_date.year
                        if s.degree_award_date
                        else (s.thesis_submission_date.year if s.thesis_submission_date else None)
                    )
                    role_lbl = "Co-Supervisor" if s.supervision_role == "CO_SUPERVISOR" else "Supervisor"
                    parts = [f"{idx}. <b>{_esc(s.scholar_name)}</b> ({_esc(role_lbl)})"]
                    if getattr(s, "batch", None):
                        parts.append(f"Batch: {_esc(s.batch)}")
                    if reg_yr:
                        parts.append(f"Registered: {reg_yr}")
                    if comp_yr:
                        parts.append(f"Year: {comp_yr}")
                    parts.append(f"Status: {_esc(s.current_status.replace('_', ' ').title())}")
                    if s.research_topic:
                        parts.append(f"Topic: {_esc(s.research_topic)}")
                    story.append(Paragraph(" — ".join(parts), s_body))

            _render_scholar_group("Ph.D. Scholars Awarded", awarded)
            _render_scholar_group("Ph.D. Scholars Submitted", submitted)
            _render_scholar_group("Currently Pursuing Scholars", pursuing)
            _render_scholar_group("Co-Supervision", co_sup)

        # 15. Awards and Fellowships
        if ws.awards or ws.fellowships:
            add_section_heading("Awards and Fellowships")
            if ws.awards:
                awards_sorted = sorted(ws.awards, key=lambda a: a.award_year or 0, reverse=True)
                for aw in awards_sorted:
                    line = f"<b>{_esc(aw.award_name)}</b> — {_esc(aw.awarding_organization)} ({aw.award_year})"
                    if aw.description:
                        line += f"<br/><font size='8' color='#475569'>{_esc(aw.description)}</font>"
                    story.append(Paragraph(line, s_body))
            if ws.fellowships:
                fell_sorted = sorted(ws.fellowships, key=lambda f: f.award_year or 0, reverse=True)
                for fe in fell_sorted:
                    dur = f", {_esc(fe.duration)}" if fe.duration else ""
                    line = f"<b>{_esc(fe.fellowship_name)}</b> — {_esc(fe.funding_organization)} ({fe.award_year}{dur})"
                    if fe.description:
                        line += f"<br/><font size='8' color='#475569'>{_esc(fe.description)}</font>"
                    story.append(Paragraph(line, s_body))

        # 16. Professional Memberships
        if ws.memberships:
            add_section_heading("Professional Memberships")
            for mem in ws.memberships:
                mid = f" (ID: {_esc(mem.membership_id)})" if mem.membership_id else ""
                line = f"<b>{_esc(mem.organization)}</b> — {_esc(mem.membership_type)}{mid} [{_esc(mem.current_status)}]"
                story.append(Paragraph(line, s_body))

        # 17. Invited Talks & Lectures
        talks_sorted = sorted(
            list(ws.talks or []),
            key=lambda t: t.event_date,
            reverse=True,
        )
        if talks_sorted:
            invited_talks = [t for t in talks_sorted if t.entry_type == "INVITED_TALK"]
            lectures = [t for t in talks_sorted if t.entry_type == "LECTURE"]
            if invited_talks or lectures:
                add_section_heading("Invited Talks & Lectures")

                def _render_talk_group(sub_label: str, items: List[Any]) -> None:
                    if not items:
                        return
                    story.append(Paragraph(f"{_esc(sub_label)} ({len(items)})", s_subsec))
                    for idx, tk in enumerate(items, start=1):
                        parts = [f"{idx}. <b>{_esc(tk.title)}</b>", _fmt_date(tk.event_date)]
                        if tk.organizer:
                            parts.append(_esc(tk.organizer))
                        if tk.venue:
                            parts.append(_esc(tk.venue))
                        line = " — ".join(parts)
                        if tk.youtube_url:
                            safe_url = _esc(tk.youtube_url)
                            line += f' • <a href="{safe_url}" color="#1d4ed8">{safe_url}</a>'
                        if tk.description:
                            line += f"<br/><font size='8' color='#475569'>{_esc(tk.description)}</font>"
                        story.append(Paragraph(line, s_body))

                _render_talk_group("Invited Talks", invited_talks)
                _render_talk_group("Lectures", lectures)

        # 18. Academic Achievements
        if ws.research_achievements:
            add_section_heading("Academic Achievements")
            story.append(Paragraph(_esc(ws.research_achievements), s_body))

        # 18. Other Academic Contributions
        if ws.professional_recognitions:
            add_section_heading("Other Academic Contributions & Recognitions")
            story.append(Paragraph(_esc(ws.professional_recognitions), s_body))

        doc.build(
            story,
            canvasmaker=lambda *args, **kwargs: _NumberedCvCanvas(
                *args,
                cv_name=ws.full_name,
                gen_date_str=gen_date_str,
                font_reg=font_reg,
                font_bold=font_bold,
                **kwargs,
            ),
        )
        return buf.getvalue()
