"""Generate a professional PDF investigation report (ReportLab).

The report consolidates case metadata, SHA-256 integrity, statistics, timeline
highlights, suspicious-activity findings, entity relationships and an optional
AI summary. Factual findings are kept clearly separate from AI interpretation.
"""
from __future__ import annotations

import io
import json
from datetime import datetime
from html import escape
from typing import Optional

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    HRFlowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle, PageBreak,
)

from .. import __version__
from ..config import settings
from . import (case_service, stats_service, evidence_service,
               timeline_service, anomaly_service, graph_service, ai_service)

NAVY = colors.HexColor("#0b1f3a")
CYAN = colors.HexColor("#0891b2")
SLATE = colors.HexColor("#334155")
LIGHT = colors.HexColor("#eef2f7")
RISK = {"high": colors.HexColor("#dc2626"),
        "medium": colors.HexColor("#d97706"),
        "low": colors.HexColor("#16a34a"),
        "unknown": colors.HexColor("#64748b")}


def _styles():
    ss = getSampleStyleSheet()
    ss.add(ParagraphStyle("TITitle", parent=ss["Title"], textColor=NAVY,
                          fontSize=24, leading=28, spaceAfter=2))
    ss.add(ParagraphStyle("TISub", parent=ss["Normal"], textColor=CYAN,
                          fontSize=11, leading=14, spaceAfter=12, alignment=TA_CENTER))
    ss.add(ParagraphStyle("TIH2", parent=ss["Heading2"], textColor=NAVY,
                          fontSize=13, leading=16, spaceBefore=14, spaceAfter=6))
    ss.add(ParagraphStyle("TIBody", parent=ss["Normal"], fontSize=9.5, leading=13,
                          textColor=SLATE, alignment=TA_LEFT))
    ss.add(ParagraphStyle("TISmall", parent=ss["Normal"], fontSize=8, leading=11,
                          textColor=colors.HexColor("#64748b")))
    ss.add(ParagraphStyle("TICell", parent=ss["Normal"], fontSize=8.5, leading=11,
                          textColor=SLATE))
    return ss


def _p(text, style):
    return Paragraph(escape(str(text if text is not None else "—")), style)


def _kv_table(rows, styles, col_widths=(45 * mm, 120 * mm)):
    data = [[_p(k, styles["TICell"]), _p(v, styles["TICell"])] for k, v in rows]
    t = Table(data, colWidths=col_widths)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), LIGHT),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("INNERGRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
        ("BOX", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    return t


def _section(story, styles, title):
    story.append(Paragraph(escape(title), styles["TIH2"]))
    story.append(HRFlowable(width="100%", thickness=1.2, color=CYAN,
                            spaceBefore=1, spaceAfter=6))


def _header_footer(canvas, doc):
    canvas.saveState()
    w, h = A4
    # Header band
    canvas.setFillColor(NAVY)
    canvas.rect(0, h - 16 * mm, w, 16 * mm, fill=1, stroke=0)
    canvas.setFillColor(CYAN)
    canvas.rect(0, h - 16.8 * mm, w, 0.8 * mm, fill=1, stroke=0)
    canvas.setFillColor(colors.white)
    canvas.setFont("Helvetica-Bold", 11)
    canvas.drawString(15 * mm, h - 10.5 * mm, "TRACEINTEL")
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(colors.HexColor("#9fb3cc"))
    canvas.drawRightString(w - 15 * mm, h - 10.5 * mm, "CONFIDENTIAL — Investigation Report")
    # Footer
    canvas.setStrokeColor(colors.HexColor("#cbd5e1"))
    canvas.line(15 * mm, 14 * mm, w - 15 * mm, 14 * mm)
    canvas.setFont("Helvetica", 7)
    canvas.setFillColor(colors.HexColor("#64748b"))
    canvas.drawString(15 * mm, 10 * mm,
                      "Investigative leads only — not proof of criminal conduct. "
                      "AI content is interpretation, separate from source evidence.")
    canvas.drawRightString(w - 15 * mm, 10 * mm, f"Page {doc.page}")
    canvas.restoreState()


def _ai_summary_text(case_id: int, include_ai: bool) -> tuple[str, bool]:
    if not include_ai or not ai_service.ai_available():
        return ("AI summary was not generated (AI disabled or no API key configured). "
                "All factual sections above are produced without AI.", False)
    ans = ai_service.investigate(
        case_id,
        "Summarize the most important findings, key contacts and suspicious activity "
        "in this investigation, citing evidence.")
    return (ans.answer, ans.ai_used)


def generate_report(case_id: int, include_ai: bool = True) -> bytes:
    case = case_service.get_case(case_id)
    if case is None:
        raise ValueError("Case not found")

    styles = _styles()
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4, topMargin=22 * mm, bottomMargin=20 * mm,
        leftMargin=15 * mm, rightMargin=15 * mm,
        title=f"TRACEINTEL Report — {case.case_number}", author="TRACEINTEL")
    story = []

    # --- Title ---
    story.append(Spacer(1, 6 * mm))
    story.append(Paragraph("Digital Forensic Investigation Report", styles["TITitle"]))
    story.append(Paragraph("Turning Digital Evidence into Actionable Intelligence",
                           styles["TISub"]))
    story.append(Spacer(1, 2 * mm))

    # --- Case information ---
    _section(story, styles, "1. Case Information")
    story.append(_kv_table([
        ("Case number", case.case_number),
        ("Case name", case.name),
        ("Description", case.description or "—"),
        ("Investigator", case.investigator_name or "—"),
        ("Investigator ID", case.investigator_id or "—"),
        ("Investigation date", case.investigation_date or "—"),
        ("Status", case.status),
        ("Report generated", datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
    ], styles))

    # --- Evidence & integrity ---
    _section(story, styles, "2. Evidence Summary & Integrity (SHA-256)")
    files = evidence_service.list_evidence_files(case_id)
    if files:
        header = ["File", "Type", "Records", "Status", "SHA-256"]
        data = [[_p(h, styles["TICell"]) for h in header]]
        for f in files:
            data.append([
                _p(f.filename, styles["TICell"]), _p(f.file_type, styles["TICell"]),
                _p(f.record_count, styles["TICell"]), _p(f.parse_status, styles["TICell"]),
                _p(f.sha256_hash, styles["TISmall"]),
            ])
        t = Table(data, colWidths=[35*mm, 20*mm, 16*mm, 18*mm, 76*mm])
        t.setStyle(_grid_style())
        story.append(t)
        story.append(Spacer(1, 2 * mm))
        story.append(_p("The original evidence is preserved unaltered; the SHA-256 hash "
                        "above fingerprints each source and allows integrity verification.",
                        styles["TISmall"]))
    else:
        story.append(_p("No evidence files recorded for this case.", styles["TIBody"]))

    # --- Statistics ---
    _section(story, styles, "3. Communication Statistics")
    ov = stats_service.overview(case_id)
    story.append(_kv_table([
        ("Total evidence records", ov["total_records"]),
        ("Contacts", ov["contacts"]),
        ("Messages", ov["messages"]),
        ("Calls", ov["calls"]),
        ("Locations", ov["locations"]),
        ("Entities (unique)", ov["entities"]),
        ("Unknown numbers (not in contacts)", ov["unknown_entities"]),
        ("Record distribution", ", ".join(f"{k}: {v}" for k, v in ov["record_distribution"].items())),
    ], styles))

    # --- Important contacts ---
    _section(story, styles, "4. Frequently Contacted Entities")
    freq = stats_service.frequent_contacts(case_id, limit=10)
    if freq:
        header = ["Entity", "Phone", "Known?", "Interactions"]
        data = [[_p(h, styles["TICell"]) for h in header]]
        for fc in freq:
            data.append([
                _p(fc["name"], styles["TICell"]),
                _p(fc["phone"], styles["TICell"]),
                _p("yes" if fc["known"] else "UNKNOWN", styles["TICell"]),
                _p(fc["interactions"], styles["TICell"]),
            ])
        t = Table(data, colWidths=[55*mm, 45*mm, 25*mm, 30*mm])
        t.setStyle(_grid_style())
        story.append(t)
    else:
        story.append(_p("No communication records to rank.", styles["TIBody"]))

    # --- Timeline highlights ---
    _section(story, styles, "5. Timeline Highlights")
    tl = timeline_service.timeline(case_id)
    if tl:
        first, last = tl[0], tl[-1]
        story.append(_kv_table([
            ("Timeline events", len(tl)),
            ("First event", f"{first['timestamp']:%Y-%m-%d %H:%M} — {first['summary']}"),
            ("Last event", f"{last['timestamp']:%Y-%m-%d %H:%M} — {last['summary']}"),
        ], styles))
        incidents = [r for r in tl if r["type"] == "incident"]
        if incidents:
            story.append(Spacer(1, 2 * mm))
            story.append(_p("Notable flagged events:", styles["TIBody"]))
            for r in incidents[:8]:
                story.append(_p(f"• {r['timestamp']:%Y-%m-%d %H:%M} — {r['summary']}",
                                styles["TISmall"]))
    else:
        story.append(_p("No time-stamped events.", styles["TIBody"]))

    # --- Findings ---
    story.append(PageBreak())
    _section(story, styles, "6. Suspicious Activity Findings")
    findings = anomaly_service.list_findings(case_id)
    if not findings:
        story.append(_p("No findings recorded. Run detection in the application to "
                        "populate this section.", styles["TIBody"]))
    else:
        for i, f in enumerate(findings, 1):
            ids = anomaly_service.finding_evidence_ids(f)
            id_str = ", ".join(f"R{x}" for x in ids[:15]) + ("…" if len(ids) > 15 else "")
            data = [
                [_p(f"{i}. {f.title}", styles["TICell"]),
                 _risk_cell(f.risk_level, styles)],
                [_p("Reason", styles["TISmall"]), _p(f.reason, styles["TICell"])],
                [_p("Method", styles["TISmall"]), _p(f.detection_method, styles["TICell"])],
                [_p("Confidence", styles["TISmall"]), _p(f.confidence, styles["TICell"])],
                [_p("Evidence", styles["TISmall"]),
                 _p(id_str or "—", styles["TICell"])],
            ]
            t = Table(data, colWidths=[30*mm, 135*mm])
            t.setStyle(TableStyle([
                ("SPAN", (0, 0), (0, 0)),
                ("BACKGROUND", (0, 0), (-1, 0), LIGHT),
                ("INNERGRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#cbd5e1")),
                ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#94a3b8")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]))
            story.append(t)
            story.append(Spacer(1, 3 * mm))

    # --- Entity relationships ---
    _section(story, styles, "7. Entity Relationship Analysis")
    G, meta = graph_service.build_graph(case_id, min_interactions=1)
    if meta["nodes"]:
        story.append(_p(f"The communication network has {meta['nodes']} entities and "
                        f"{meta['edges']} connections, including {meta['unknown_nodes']} "
                        "unknown number(s) not in the contact list.", styles["TIBody"]))
        if meta["owner"] is not None:
            story.append(Spacer(1, 1.5 * mm))
            story.append(_p("Strongest connections to the device owner:", styles["TIBody"]))
            for c in graph_service.connection_summary(G, meta["owner"])[:8]:
                tag = "" if c["kind"] != "unknown" else " [UNKNOWN NUMBER]"
                story.append(_p(
                    f"• {c['label']}{tag} — {c['interactions']} interactions "
                    f"({c['messages']} msg, {c['calls']} call)", styles["TISmall"]))
    else:
        story.append(_p("No communication links to analyze.", styles["TIBody"]))

    # --- AI summary (clearly separated) ---
    _section(story, styles, "8. AI Investigation Summary (Interpretation)")
    ai_text, ai_used = _ai_summary_text(case_id, include_ai)
    tag = "AI-generated interpretation — verify against the cited records." if ai_used \
        else "Not AI-generated."
    story.append(_p(tag, styles["TISmall"]))
    story.append(Spacer(1, 1.5 * mm))
    for para in str(ai_text).split("\n"):
        if para.strip():
            story.append(_p(para.strip().lstrip("*# "), styles["TIBody"]))

    # --- Methodology ---
    _section(story, styles, "9. Methodology & Limitations")
    for line in [
        "Evidence was ingested, SHA-256 hashed and preserved unaltered, then normalized "
        "into a case-scoped database.",
        "Statistics are computed directly from stored records (no hardcoded values).",
        "Suspicious-activity findings come from transparent rule-based heuristics and are "
        "investigative leads, not proof of criminal conduct.",
        "The AI assistant answers only from retrieved records and cites evidence IDs; it "
        "does not make legal conclusions.",
        "Limitations: synthetic/test data may not reflect real-world complexity; vendor "
        "binary UFDR containers are not parsed; time zones are treated as recorded.",
        f"Generated by TRACEINTEL v{__version__} using model '{settings.model}'.",
    ]:
        story.append(_p("• " + line, styles["TISmall"]))

    doc.build(story, onFirstPage=_header_footer, onLaterPages=_header_footer)
    return buf.getvalue()


def _grid_style():
    return TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 8.5),
        ("INNERGRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#cbd5e1")),
        ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#94a3b8")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ])


def _risk_cell(level: str, styles):
    color = RISK.get(level, RISK["unknown"])
    p = Paragraph(f'<font color="white"><b>{escape(level.upper())}</b></font>',
                  ParagraphStyle("risk", parent=styles["TICell"], alignment=TA_CENTER,
                                 backColor=color))
    return p
