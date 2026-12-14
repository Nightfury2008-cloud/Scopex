from __future__ import annotations

import io
from datetime import UTC, datetime

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    ListFlowable,
    ListItem,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from sqlalchemy.orm import Session

from app.config import APP_NAME, APP_VERSION, TAGLINE, settings
from app.models import Assessment, Evidence, Finding
from app.reports.model import SEVERITY_ORDER, build_report_model

INK = colors.HexColor("#1b232c")
ACCENT = colors.HexColor("#2f9e8f")
MUTED = colors.HexColor("#5c6b7a")
BORDER = colors.HexColor("#d5dde4")
CRITICAL = colors.HexColor("#b3261e")
HIGH = colors.HexColor("#c25a1c")
MEDIUM = colors.HexColor("#b5851a")
LOW = colors.HexColor("#2f6f9e")
INFO = colors.HexColor("#6b7a88")

SEVERITY_COLOR = {
    "critical": CRITICAL,
    "high": HIGH,
    "medium": MEDIUM,
    "low": LOW,
    "info": INFO,
}


def _styles():
    styles = getSampleStyleSheet()
    styles.add(
        ParagraphStyle(
            name="CoverTitle",
            fontName="Helvetica-Bold",
            fontSize=26,
            leading=30,
            textColor=INK,
            spaceAfter=6,
        )
    )
    styles.add(
        ParagraphStyle(
            name="CoverSub",
            fontName="Helvetica",
            fontSize=12,
            leading=16,
            textColor=ACCENT,
        )
    )
    styles.add(
        ParagraphStyle(
            name="Section",
            fontName="Helvetica-Bold",
            fontSize=15,
            leading=19,
            textColor=INK,
            spaceBefore=14,
            spaceAfter=8,
        )
    )
    styles.add(
        ParagraphStyle(
            name="Body2",
            fontName="Helvetica",
            fontSize=9.5,
            leading=13,
            textColor=INK,
            spaceAfter=4,
        )
    )
    styles.add(
        ParagraphStyle(
            name="Mono",
            fontName="Courier",
            fontSize=8,
            leading=11,
            textColor=MUTED,
        )
    )
    styles.add(
        ParagraphStyle(
            name="Small",
            fontName="Helvetica",
            fontSize=8,
            leading=11,
            textColor=MUTED,
        )
    )
    return styles


def build_pdf(db: Session, assessment: Assessment) -> bytes:
    model = build_report_model(db, assessment)
    styles = _styles()
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title=f"{APP_NAME} Report - {assessment.name}",
        author=APP_NAME,
    )
    story: list = []
    generated = datetime.now(UTC)

    story.append(Spacer(1, 60 * mm))
    story.append(Paragraph(APP_NAME, styles["CoverTitle"]))
    story.append(Paragraph(TAGLINE, styles["CoverSub"]))
    story.append(Spacer(1, 10 * mm))
    story.append(Paragraph("Security Assessment Report", styles["Section"]))
    story.append(Paragraph(_esc(assessment.name), styles["Body2"]))
    story.append(
        Paragraph(f"Generated: {generated.strftime('%Y-%m-%d %H:%M UTC')}", styles["Small"])
    )
    story.append(Paragraph(f"SCOPEX version {APP_VERSION}", styles["Small"]))
    if assessment.is_demo:
        story.append(Spacer(1, 6 * mm))
        story.append(
            Paragraph("DEMO / SAMPLE DATA — NOT REAL ASSESSMENT RESULTS", styles["CoverSub"])
        )
    story.append(PageBreak())

    story.append(Paragraph("1. Assessment details", styles["Section"]))
    details = [
        ["Field", "Value"],
        ["Assessment", assessment.name],
        ["Status", assessment.status],
        ["Created", assessment.created_at.strftime("%Y-%m-%d %H:%M UTC")],
        ["Client / target note", assessment.client_note or "—"],
        ["Description", assessment.description or "—"],
        ["Data classification", "DEMO" if assessment.is_demo else "Real assessment"],
    ]
    story.append(_table(details, styles))

    story.append(Paragraph("2. Authorization & scope", styles["Section"]))
    if model.authorization:
        auth = model.authorization
        story.append(
            Paragraph(
                f"Acknowledged by <b>{_esc(auth.acknowledged_by)}</b> at "
                f"{auth.acknowledged_at.strftime('%Y-%m-%d %H:%M UTC')}.",
                styles["Body2"],
            )
        )
        story.append(Paragraph(_esc(auth.authorization_note), styles["Body2"]))
    else:
        story.append(Paragraph("No authorization acknowledgement recorded.", styles["Body2"]))
    scope_rows = [["Kind", "Value", "Excluded"]]
    for rule in model.scope_rules:
        scope_rows.append([rule.kind, rule.value, "yes" if rule.is_excluded else "no"])
    if len(scope_rows) == 1:
        scope_rows.append(["—", "No explicit scope rules (private/loopback lab default)", "—"])
    story.append(_table(scope_rows, styles))

    story.append(Paragraph("3. Methodology", styles["Section"]))
    story.append(
        Paragraph(
            "SCOPEX performed only safe, non-invasive observations: HTTP configuration "
            "headers, TLS certificate posture, cookie attributes, server metadata, limited "
            "HTTP method advertisement, conservative TCP reachability, and read-only local "
            "host baseline inspection. No exploitation, credential attacks, brute force, or "
            "destructive testing was performed. Findings may originate from SCOPEX checks or "
            "from imported Nmap XML / SARIF data, and provenance is preserved.",
            styles["Body2"],
        )
    )
    method_rows = [["Source", "Count"]]
    for source, count in model.source_counts.items():
        method_rows.append([source, str(count)])
    story.append(_table(method_rows, styles))

    story.append(PageBreak())
    story.append(Paragraph("4. Executive summary", styles["Section"]))
    summary_rows = [["Severity", "Count"]]
    for severity in SEVERITY_ORDER:
        summary_rows.append([severity.capitalize(), str(model.severity_counts.get(severity, 0))])
    summary_rows.append(["Total", str(len(model.findings))])
    story.append(_table(summary_rows, styles))
    story.append(Spacer(1, 4 * mm))
    story.append(Paragraph(_exec_summary(model), styles["Body2"]))

    story.append(Paragraph("5. Detailed findings", styles["Section"]))
    if not model.findings:
        story.append(Paragraph("No findings were recorded for this assessment.", styles["Body2"]))
    for index, finding in enumerate(model.findings, start=1):
        story.extend(_finding_block(index, finding, styles))

    story.append(PageBreak())
    story.append(Paragraph("6. Evidence index", styles["Section"]))
    if model.evidence:
        rows = [["Evidence ID", "Kind", "Origin", "SHA-256", "Target"]]
        for ev in model.evidence:
            rows.append(
                [
                    ev.id,
                    ev.kind,
                    ev.origin,
                    ev.sha256[:16] + "…",
                    (ev.target or "—")[:40],
                ]
            )
        story.append(_table(rows, styles, small=True))
    else:
        story.append(Paragraph("No evidence artifacts recorded.", styles["Body2"]))

    story.append(Paragraph("7. Limitations", styles["Section"]))
    limitations = [
        "SCOPEX performs non-invasive configuration observations only; it does not prove exploitability.",
        "Absence of a finding is not evidence that a system is secure.",
        "Imported results (Nmap, SARIF) are third-party observations and are labelled as such.",
        "Local host auditing covers a limited, read-only subset of configuration.",
        "Findings are observations, potential issues, or verified items; classifications are stated explicitly.",
    ]
    story.append(
        ListFlowable(
            [ListItem(Paragraph(_esc(item), styles["Body2"])) for item in limitations],
            bulletType="bullet",
        )
    )
    story.append(Spacer(1, 6 * mm))
    story.append(
        Paragraph(
            f"End of report. Generated locally by {APP_NAME} at "
            f"{generated.strftime('%Y-%m-%d %H:%M UTC')}. No data left this machine.",
            styles["Small"],
        )
    )

    doc.build(story)
    return buffer.getvalue()


def _exec_summary(model) -> str:
    counts = model.severity_counts
    parts = [f"{counts.get(s, 0)} {s}" for s in SEVERITY_ORDER if counts.get(s, 0)]
    if not parts:
        return "No findings were identified from the executed checks and imported data."
    return (
        f"This assessment recorded {len(model.findings)} finding(s): "
        + ", ".join(parts)
        + ". Review the detailed findings and evidence index below. "
        "Severity reflects SCOPEX's conservative classification and must be validated by the operator."
    )


def _finding_block(index: int, finding: Finding, styles) -> list:
    color = SEVERITY_COLOR.get(finding.severity, MUTED)
    header = Table(
        [
            [
                Paragraph(
                    f"<b>{index}. {_esc(finding.title)}</b>",
                    ParagraphStyle(
                        "FH", fontName="Helvetica-Bold", fontSize=10.5, leading=13, textColor=INK
                    ),
                ),
                Paragraph(
                    f'<font color="{_hex(color)}"><b>{finding.severity.upper()}</b></font>',
                    ParagraphStyle("FS", fontName="Helvetica-Bold", fontSize=9, leading=12),
                ),
            ]
        ],
        colWidths=[140 * mm, 30 * mm],
    )
    header.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LINEBELOW", (0, 0), (-1, -1), 0.6, color),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    block: list = [header, Spacer(1, 1.5 * mm)]
    meta = (
        f"Target: {_esc(finding.affected_target or '—')} | "
        f"Confidence: {finding.confidence} | Classification: {finding.classification} | "
        f"Status: {finding.status} | Source: {finding.source}"
    )
    block.append(Paragraph(meta, styles["Small"]))
    block.append(Spacer(1, 1 * mm))
    block.append(Paragraph(_esc(finding.description or "—"), styles["Body2"]))
    if finding.remediation:
        block.append(Paragraph(f"<b>Remediation:</b> {_esc(finding.remediation)}", styles["Body2"]))
    if finding.evidence:
        refs = ", ".join(f"{ev.id} ({ev.sha256[:12]}…)" for ev in finding.evidence)
        block.append(Paragraph(f"<b>Evidence:</b> {_esc(refs)}", styles["Mono"]))
    block.append(Spacer(1, 4 * mm))
    return block


def _table(rows, styles, small: bool = False) -> Table:
    col_width = 170 * mm
    ncols = len(rows[0])
    table = Table(rows, colWidths=[col_width / ncols] * ncols if small else None)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eef2f5")),
                ("TEXTCOLOR", (0, 0), (-1, 0), INK),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 7.5 if small else 8.5),
                ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    return table


def _hex(color: colors.Color) -> str:
    return "#" + color.hexval()[2:]


def _esc(text: str) -> str:
    return (text or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def report_path_for(evidence: Evidence) -> str:
    return evidence.storage_path


def write_report_artifact(db: Session, assessment: Assessment):
    from app.evidence.store import create_evidence

    pdf_bytes = build_pdf(db, assessment)
    evidence = create_evidence(
        db,
        assessment_id=assessment.id,
        kind="report",
        origin="report",
        source="SCOPEX Report Studio",
        summary=f"PDF assessment report for {assessment.name}",
        content=pdf_bytes,
        content_type="application/pdf",
        target=assessment.name,
        metadata={"generated_at": datetime.now(UTC).isoformat()},
        is_demo=assessment.is_demo,
    )
    return evidence, pdf_bytes


def report_size_limit() -> int:
    return settings.max_import_bytes
