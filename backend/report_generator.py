"""PDF harvest inspection certificate generator using ReportLab."""
from __future__ import annotations

import io
from typing import Any
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


STAGE_HEX: dict[str, str] = {
    "READY_TO_HARVEST": "#15803D",
    "ALMOST_READY": "#CA8A04",
    "UNRIPE": "#0F766E",
    "OVERRIPE": "#B45309",
    "NOT_PINEAPPLE": "#475569",
}


def build_scan_pdf(scan: dict[str, Any]) -> bytes:
    """Render a structured harvest inspection PDF report for a saved scan."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title=f"Pineapple Harvest Report #{scan['id']}",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ReportTitle",
        parent=styles["Heading1"],
        fontSize=18,
        textColor=colors.HexColor("#064E3B"),
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "ReportSub",
        parent=styles["Normal"],
        fontSize=10,
        textColor=colors.HexColor("#475569"),
        spaceAfter=10,
    )
    section_style = ParagraphStyle(
        "SectionHead",
        parent=styles["Heading2"],
        fontSize=12,
        textColor=colors.HexColor("#065F46"),
        spaceBefore=10,
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "BodyCopy",
        parent=styles["Normal"],
        fontSize=9.5,
        leading=13,
        textColor=colors.HexColor("#1E293B"),
    )

    payload = scan.get("payload_json") or {}
    stage_code = scan["overall_stage_code"]
    badge_color = colors.HexColor(STAGE_HEX.get(stage_code, "#334155"))

    elements: list[Any] = [
        Paragraph("Pineapple Harvest Readiness Inspection Report", title_style),
        Paragraph(
            f"Scan #{scan['id']} &bull; Captured: {escape(str(scan['created_at']))} &bull; "
            f"Block: {escape(str(scan.get('field_block', 'Main Field')))} &bull; "
            f"Source: {escape(str(scan['source_type']).upper())}",
            subtitle_style,
        ),
    ]

    verdict_table = Table(
        [
            ["Overall Verdict", scan["overall_stage_label"]],
            ["Harvest Decision", payload.get("overall_harvest_decision", "N/A").replace("_", " ")],
            ["AI Confidence", f"{round(float(scan['overall_confidence']) * 100, 1)}%"],
            ["Pineapples Detected", f"{scan['pineapple_count']} ({scan['ready_count']} ready to harvest)"],
            ["Inference Latency", f"{scan['inference_ms']:.1f} ms (Offline Vision AI)"],
            ["Summary", Paragraph(escape(str(scan["summary"])), body_style)],
        ],
        colWidths=[45 * mm, 128 * mm],
    )
    verdict_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#ECFDF5")),
                ("BACKGROUND", (1, 0), (1, 0), badge_color),
                ("TEXTCOLOR", (1, 0), (1, 0), colors.white),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9.5),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.append(verdict_table)

    detections = payload.get("detections") or []
    if detections:
        elements.append(Paragraph("Individual Fruit Detections & Botanical Maturity", section_style))
        rows = [["#", "Stage", "Confidence", "Shell Yellow %", "Base -> Top %", "Crown Fresh %", "Harvest Guidance"]]
        for det in detections:
            bot = det["botanical"]
            rows.append(
                [
                    str(det["detection_id"]),
                    det["stage_label"],
                    f"{round(det['ripeness_confidence'] * 100, 1)}%",
                    f"{bot['yellowing_pct']:.1f}%",
                    f"{bot['base_golden_pct']:.0f}% -> {bot['top_golden_pct']:.0f}%",
                    f"{bot['crown_freshness_pct']:.0f}%",
                    Paragraph(det["harvest_window"], body_style),
                ]
            )
        det_table = Table(
            rows,
            colWidths=[9 * mm, 32 * mm, 20 * mm, 24 * mm, 25 * mm, 22 * mm, 41 * mm],
        )
        det_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#065F46")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        elements.append(det_table)

        elements.append(Spacer(1, 6))
        for det in detections:
            elements.append(
                Paragraph(
                    f"<b>Fruit #{det['detection_id']} Notes:</b> {escape(str(det['explanation']))} "
                    f"<i>Storage:</i> {escape(str(det['storage_guidance']))}",
                    body_style,
                )
            )
            elements.append(Spacer(1, 3))

    if scan.get("verified_stage"):
        elements.append(Spacer(1, 6))
        elements.append(
            Paragraph(
                f"<b>Field Inspector Verification:</b> {escape(str(scan['verified_stage']))} "
                f"{('— ' + escape(str(scan['notes']))) if scan.get('notes') else ''}",
                body_style,
            )
        )

    doc.build(elements)
    return buffer.getvalue()
