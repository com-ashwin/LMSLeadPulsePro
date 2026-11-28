"""Multi-format Export Engine: CSV (UTF-8 BOM), styled Excel (.xlsx), PDF Report (ReportLab), and JSON."""

from __future__ import annotations

import csv
import io
import json
from datetime import datetime, timezone
from xml.sax.saxutils import escape

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.models.leads import Lead
from app.models.opportunities import Opportunity, Pitch
from app.models.project import Project


def _serialize_lead_bundle(
    lead: Lead,
    opps_by_lead: dict[str, list[Opportunity]],
    pitches_by_lead: dict[str, list[Pitch]],
) -> dict:
    emails = [c for c in lead.contacts if c.contact_type == "email"]
    phones = [c for c in lead.contacts if c.contact_type == "phone"]
    lead_opps = [o for o in opps_by_lead.get(lead.id, []) if not o.is_dismissed]
    lead_pitches = pitches_by_lead.get(lead.id, [])
    approved_pitches = [p for p in lead_pitches if p.status == "approved"]
    primary_pitch = approved_pitches[0] if approved_pitches else (lead_pitches[0] if lead_pitches else None)

    return {
        "id": lead.id,
        "company_name": lead.company_name,
        "website_url": lead.website_url or "",
        "domain": lead.domain or "",
        "industry": lead.industry or "",
        "category": lead.category or "",
        "location": lead.location_full or "",
        "company_size": lead.company_size or "",
        "source_provider": lead.source_provider,
        "source_url": lead.source_url or "",
        "pipeline_stage": lead.pipeline_stage,
        "enrichment_status": lead.enrichment_status,
        "overall_score": round(lead.score.overall_score, 1) if lead.score else 0.0,
        "priority": lead.score.priority if lead.score else "unscored",
        "primary_email": emails[0].value if emails else "",
        "primary_email_status": emails[0].verification_status if emails else "",
        "primary_phone": phones[0].value if phones else "",
        "contacts": [
            {
                "type": c.contact_type,
                "value": c.value,
                "label": c.label,
                "verification_status": c.verification_status,
                "mx_valid": c.mx_valid,
                "source_url": c.source_url,
                "verified_at": c.verified_at.isoformat() if c.verified_at else None,
            }
            for c in lead.contacts
        ],
        "opportunities": [
            {
                "id": o.id,
                "title": o.title,
                "type": o.opportunity_type,
                "classification": o.fact_classification,
                "confidence": o.confidence_level,
                "observed_evidence": o.observed_evidence,
                "source_url": o.source_url,
                "how_product_helps": o.how_product_helps,
                "suggested_approach": o.suggested_approach,
                "recommended_pitch_angle": o.recommended_pitch_angle,
            }
            for o in lead_opps
        ],
        "pitches": [
            {
                "id": p.id,
                "format": p.pitch_format,
                "tone": p.tone,
                "status": p.status,
                "subject_line": p.subject_line,
                "body": p.body,
                "call_to_action": p.call_to_action,
                "fact_check_passed": p.fact_check_passed,
            }
            for p in lead_pitches
        ],
        "top_opportunity": lead_opps[0].title if lead_opps else "",
        "primary_pitch_subject": primary_pitch.subject_line if primary_pitch else "",
        "primary_pitch_body": primary_pitch.body if primary_pitch else "",
    }


def export_csv_bytes(
    project: Project,
    leads: list[Lead],
    opps_by_lead: dict[str, list[Opportunity]],
    pitches_by_lead: dict[str, list[Pitch]],
) -> bytes:
    """Export UTF-8 with BOM CSV file for clean Excel & spreadsheet imports."""
    buf = io.StringIO()
    fieldnames = [
        "company_name",
        "domain",
        "website_url",
        "industry",
        "location",
        "company_size",
        "score",
        "priority",
        "pipeline_stage",
        "primary_email",
        "email_verification_status",
        "primary_phone",
        "source_provider",
        "source_url",
        "top_opportunity",
        "primary_pitch_subject",
        "primary_pitch_body",
    ]
    writer = csv.DictWriter(buf, fieldnames=fieldnames)
    writer.writeheader()
    for lead in leads:
        row = _serialize_lead_bundle(lead, opps_by_lead, pitches_by_lead)
        writer.writerow(
            {
                "company_name": row["company_name"],
                "domain": row["domain"],
                "website_url": row["website_url"],
                "industry": row["industry"],
                "location": row["location"],
                "company_size": row["company_size"],
                "score": row["overall_score"],
                "priority": row["priority"],
                "pipeline_stage": row["pipeline_stage"],
                "primary_email": row["primary_email"],
                "email_verification_status": row["primary_email_status"],
                "primary_phone": row["primary_phone"],
                "source_provider": row["source_provider"],
                "source_url": row["source_url"],
                "top_opportunity": row["top_opportunity"],
                "primary_pitch_subject": row["primary_pitch_subject"],
                "primary_pitch_body": row["primary_pitch_body"],
            }
        )
    return buf.getvalue().encode("utf-8-sig")


def export_xlsx_bytes(
    project: Project,
    leads: list[Lead],
    opps_by_lead: dict[str, list[Opportunity]],
    pitches_by_lead: dict[str, list[Pitch]],
) -> bytes:
    """Generate a styled multi-tab Excel workbook via openpyxl."""
    wb = Workbook()
    header_fill = PatternFill(start_color="1C1B18", end_color="1C1B18", fill_type="solid")
    header_font = Font(name="Calibri", size=11, bold=True, color="FAF9F6")
    alt_fill = PatternFill(start_color="FAF9F6", end_color="FAF9F6", fill_type="solid")

    def style_sheet(ws, headers: list[str], rows: list[list]):
        ws.append(headers)
        for col_idx in range(1, len(headers) + 1):
            cell = ws.cell(row=1, column=col_idx)
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(vertical="center", wrap_text=True)
        for r_idx, row_vals in enumerate(rows, start=2):
            ws.append(row_vals)
            if r_idx % 2 == 0:
                for col_idx in range(1, len(headers) + 1):
                    ws.cell(row=r_idx, column=col_idx).fill = alt_fill
        ws.freeze_panes = "A2"
        for col_idx, header in enumerate(headers, start=1):
            max_len = max(
                [len(str(header))] + [len(str(r[col_idx - 1])[:45]) for r in rows]
                if rows
                else [len(str(header))]
            )
            ws.column_dimensions[get_column_letter(col_idx)].width = min(max(max_len + 4, 14), 48)

    ws_leads = wb.active
    ws_leads.title = "Leads Overview"
    lead_rows = []
    contact_rows = []
    opp_rows = []
    pitch_rows = []

    for lead in leads:
        bundle = _serialize_lead_bundle(lead, opps_by_lead, pitches_by_lead)
        lead_rows.append(
            [
                bundle["company_name"],
                bundle["domain"],
                bundle["industry"],
                bundle["location"],
                bundle["company_size"],
                bundle["overall_score"],
                bundle["priority"],
                bundle["pipeline_stage"],
                bundle["primary_email"],
                bundle["primary_email_status"],
                bundle["primary_phone"],
                bundle["source_provider"],
                bundle["top_opportunity"],
            ]
        )
        for c in bundle["contacts"]:
            contact_rows.append(
                [
                    bundle["company_name"],
                    c["type"],
                    c["value"],
                    c["label"],
                    c["verification_status"],
                    "Yes" if c["mx_valid"] else ("No" if c["mx_valid"] is False else "Unchecked"),
                    c["source_url"] or "",
                    c["verified_at"] or "",
                ]
            )
        for o in bundle["opportunities"]:
            opp_rows.append(
                [
                    bundle["company_name"],
                    o["title"],
                    o["classification"],
                    o["confidence"],
                    o["observed_evidence"],
                    o["source_url"] or "",
                    o["how_product_helps"],
                ]
            )
        for p in bundle["pitches"]:
            pitch_rows.append(
                [
                    bundle["company_name"],
                    p["format"],
                    p["tone"],
                    p["status"],
                    "Passed" if p["fact_check_passed"] else "Review",
                    p["subject_line"],
                    p["body"],
                ]
            )

    style_sheet(
        ws_leads,
        [
            "Company Name",
            "Domain",
            "Industry",
            "Location",
            "Company Size",
            "Score",
            "Priority",
            "Pipeline Stage",
            "Primary Email",
            "Verification Status",
            "Primary Phone",
            "Source",
            "Top Opportunity",
        ],
        lead_rows,
    )

    ws_contacts = wb.create_sheet("Contacts & Verification")
    style_sheet(
        ws_contacts,
        ["Company", "Type", "Value", "Label", "Verification Status", "MX Valid", "Source URL", "Verified At"],
        contact_rows,
    )

    ws_opps = wb.create_sheet("Opportunities")
    style_sheet(
        ws_opps,
        ["Company", "Opportunity Title", "Classification", "Confidence", "Observed Evidence", "Source URL", "How Product Helps"],
        opp_rows,
    )

    ws_pitches = wb.create_sheet("Pitches")
    style_sheet(
        ws_pitches,
        ["Company", "Format", "Tone", "Status", "Fact Check", "Subject Line", "Body"],
        pitch_rows,
    )

    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def export_pdf_bytes(
    project: Project,
    leads: list[Lead],
    opps_by_lead: dict[str, list[Opportunity]],
    pitches_by_lead: dict[str, list[Pitch]],
) -> bytes:
    """Generate a clean ReportLab PDF intelligence brief for exported leads."""
    out = io.BytesIO()
    doc = SimpleDocTemplate(
        out,
        pagesize=letter,
        rightMargin=0.55 * inch,
        leftMargin=0.55 * inch,
        topMargin=0.6 * inch,
        bottomMargin=0.6 * inch,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "LPTitle", parent=styles["Heading1"], fontSize=18, textColor=colors.HexColor("#1C1B18"), spaceAfter=6
    )
    meta_style = ParagraphStyle(
        "LPMeta", parent=styles["Normal"], fontSize=9, textColor=colors.HexColor("#5C605C"), spaceAfter=14
    )
    section_style = ParagraphStyle(
        "LPSection", parent=styles["Heading2"], fontSize=12, textColor=colors.HexColor("#1C1B18"), spaceBefore=10, spaceAfter=6
    )
    body_style = ParagraphStyle(
        "LPBody", parent=styles["Normal"], fontSize=9, leading=13, textColor=colors.HexColor("#1C1B18")
    )

    story = [
        Paragraph(f"LeadPulse Export Report: {escape(project.name)}", title_style),
        Paragraph(
            f"Generated {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')} | "
            f"Exported Leads: {len(leads)} | Industry: {escape(project.industry or 'General')}",
            meta_style,
        ),
    ]

    summary_data = [["Company", "Domain", "Score", "Email (Status)", "Top Opportunity"]]
    for lead in leads[:40]:
        b = _serialize_lead_bundle(lead, opps_by_lead, pitches_by_lead)
        summary_data.append(
            [
                b["company_name"][:26],
                b["domain"][:24] or "—",
                f"{b['overall_score']} ({b['priority']})",
                f"{b['primary_email'][:22]} ({b['primary_email_status']})" if b["primary_email"] else "—",
                (b["top_opportunity"][:32] + "...") if len(b["top_opportunity"]) > 32 else (b["top_opportunity"] or "—"),
            ]
        )

    table = Table(summary_data, colWidths=[1.4 * inch, 1.3 * inch, 0.9 * inch, 1.8 * inch, 1.9 * inch])
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1C1B18")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#FAF9F6")),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E6E4DD")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#FAF9F6")]),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(table)
    story.append(Spacer(1, 14))

    for lead in leads[:15]:
        b = _serialize_lead_bundle(lead, opps_by_lead, pitches_by_lead)
        if not b["opportunities"] and not b["pitches"]:
            continue
        story.append(Paragraph(f"{escape(b['company_name'])} ({escape(b['location'] or 'Location unknown')})", section_style))
        for opp in b["opportunities"][:2]:
            story.append(
                Paragraph(
                    f"<b>Opportunity [{escape(opp['classification'])}]:</b> {escape(opp['title'])}<br/>"
                    f"<i>Evidence:</i> {escape(opp['observed_evidence'])}<br/>"
                    f"<i>How {escape(project.name)} helps:</i> {escape(opp['how_product_helps'])}",
                    body_style,
                )
            )
            story.append(Spacer(1, 4))
        if b["primary_pitch_body"]:
            story.append(
                Paragraph(
                    f"<b>Pitch Draft ({escape(b['primary_pitch_subject'] or 'Outreach')}):</b><br/>{escape(b['primary_pitch_body']).replace(chr(10), '<br/>')}",
                    body_style,
                )
            )
            story.append(Spacer(1, 8))

    doc.build(story)
    return out.getvalue()


def export_json_bytes(
    project: Project,
    leads: list[Lead],
    opps_by_lead: dict[str, list[Opportunity]],
    pitches_by_lead: dict[str, list[Pitch]],
) -> bytes:
    """Export structured UTF-8 JSON containing project context, leads, opportunities, and pitches."""
    payload = {
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "project": {
            "id": project.id,
            "name": project.name,
            "industry": project.industry,
        },
        "total_leads": len(leads),
        "leads": [_serialize_lead_bundle(lead, opps_by_lead, pitches_by_lead) for lead in leads],
    }
    return json.dumps(payload, indent=2, ensure_ascii=False).encode("utf-8")
