import io
from datetime import date
from typing import List, Optional
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, HRFlowable
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm


def generate_pdf_report(
    verdict: str,
    risk_level: str,
    monthly_cost_base: float,
    p95_cost: float,
    probability_safe: float,
    max_possible_cost: float,
    necessity_degree: float,
    risk_reason: str,
    main_driver: str,
    recommended_actions: List[str],
    chart_buf: Optional[io.BytesIO] = None,
    property_address: str = "Bostadsrättsanalys"
) -> io.BytesIO:
    pdf_buf = io.BytesIO()

    # Marginaler: Tillräckligt stora för att kännas luftigt, men inte slösa yta
    doc = SimpleDocTemplate(
        pdf_buf,
        pagesize=A4,
        rightMargin=1.0 * cm,
        leftMargin=1.0 * cm,
        topMargin=1.0 * cm,
        bottomMargin=1.0 * cm
    )

    story = []
    styles = getSampleStyleSheet()

    # Färgpalett: Seriöst med lugn
    PRIMARY_COLOR = colors.HexColor("#0F172A")
    SECONDARY_COLOR = colors.HexColor("#2563EB")
    TEXT_MUTED = colors.HexColor("#475569")
    BG_LIGHT = colors.HexColor("#F8FAFC")

    risk_colors = {
        "Low": colors.HexColor("#16A34A"),
        "Låg": colors.HexColor("#16A34A"),
        "Medium": colors.HexColor("#CA8A04"),
        "High": colors.HexColor("#EA580C"),
        "Hög": colors.HexColor("#EA580C"),
        "Critical": colors.HexColor("#DC2626"),
    }
    risk_map = {
        "Low": "LÅG",
        "Låg": "LÅG",
        "Medium": "MÅTTLIG",
        "High": "HÖG",
        "Hög": "HÖG",
        "Critical": "KRITISK",
    }

    RISK_COLOR = risk_colors.get(risk_level, SECONDARY_COLOR)
    risk_display = risk_map.get(risk_level, risk_level.upper())

    # Textstilar: Större och tydligare för alla åldrar
    title_style = ParagraphStyle(
        'DocTitle', parent=styles['Heading1'],
        fontSize=18, leading=22, textColor=PRIMARY_COLOR, spaceAfter=4
    )
    subtitle_style = ParagraphStyle(
        'DocSubtitle', parent=styles['Normal'],
        fontSize=9, leading=11, textColor=TEXT_MUTED
    )
    section_heading = ParagraphStyle(
        'SectionHeading', parent=styles['Heading2'],
        fontSize=12, leading=14, textColor=PRIMARY_COLOR, spaceBefore=8, spaceAfter=3
    )
    body_style = ParagraphStyle(
        'BodyTextCustom', parent=styles['Normal'],
        fontSize=9, leading=12, textColor=PRIMARY_COLOR
    )
    # Guide och åtgärder: Extra tydliga, större text
    guide_style = ParagraphStyle(
        'GuideTextCustom', parent=styles['Normal'],
        fontSize=10, leading=13, textColor=PRIMARY_COLOR
    )
    table_header_style = ParagraphStyle(
        'TableHeaderCustom', parent=styles['Normal'],
        fontSize=9, leading=12, textColor=colors.white
    )

    today_str = date.today().strftime("%Y-%m-%d")

    # HEADER: Enkel och tydlig
    
    header_data = [
        [
            Paragraph("<b>KÖPBLICK</b>", title_style),
            Paragraph(f"<b>Datum:</b> {today_str}<br/><b>Objekt:</b> {property_address}", subtitle_style)
        ]
    ]
    header_table = Table(header_data, colWidths=[13.0 * cm, 6.2 * cm])
    header_table.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('ALIGN', (1, 0), (1, 0), 'RIGHT'),
    ]))
    story.append(header_table)
    story.append(Spacer(1, 0.15 * cm))
    story.append(HRFlowable(width="100%", thickness=1, color=PRIMARY_COLOR, spaceAfter=6, spaceBefore=2))

    # HERO BOX: Verdict + Riskdrivare
    
    verdict_text = (
        f"<b>Kalkylresultat:</b> "
        f"<font color='{RISK_COLOR.hexval()}'><b>{risk_display} RISK</b></font><br/>"
        f"{verdict}"
    )

    hero_data = [
        [
            Paragraph(verdict_text, body_style),
            Paragraph(f"<b>Huvudriskdrivare:</b><br/>{main_driver}", body_style)
        ]
    ]
    hero_table = Table(hero_data, colWidths=[13.0 * cm, 6.2 * cm])
    hero_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), BG_LIGHT),
        ('BOX', (0, 0), (-1, -1), 1, colors.HexColor("#E2E8F0")),
        ('PADDING', (0, 0), (-1, -1), 6),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
    ]))
    story.append(hero_table)
    story.append(Spacer(1, 0.2 * cm))

    # NYCKELTALSTABELL: Större text, tydligare förklaringar
    
    story.append(Paragraph("<b>Ekonomiska Nyckeltal</b>", section_heading))
    story.append(Spacer(1, 0.1 * cm))

    raw_kpi = [
        ["Mått", "Värde", "Förklaring"],
        ["Förväntad månadskostnad", f"{monthly_cost_base:,.0f} kr/mån".replace(',', ' '),
         "Den kostnad du kan räkna med i ett normalt läge."],
        ["Riskscenario (P95)", f"{p95_cost:,.0f} kr/mån".replace(',', ' '),
         "I nästan alla rimliga fall (95 %) blir kostnaden inte högre än detta."],
        ["Sannolikhet för säker budget", f"{probability_safe:.1f} %",
         "Hur ofta din månadskostnad ryms inom din budget."],
        ["Stresscenario (Max)", f"{max_possible_cost:,.0f} kr/mån".replace(',', ' '),
         "Kostnad om ränta och avgifter höjs mycket."]
    ]

    kpi_data = []
    for idx, row in enumerate(raw_kpi):
        current_style = table_header_style if idx == 0 else body_style
        kpi_data.append([Paragraph(cell, current_style) for cell in row])

    kpi_table = Table(kpi_data, colWidths=[5.5 * cm, 3.6 * cm, 10.1 * cm])
    kpi_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), PRIMARY_COLOR),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, BG_LIGHT]),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ('PADDING', (0, 0), (-1, -1), 4),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ]))
    story.append(kpi_table)
    story.append(Spacer(1, 0.25 * cm))

    # DIAGRAM: Sannolikhetsfördelning
    
    if chart_buf:
        story.append(Paragraph("<b>Sannolikhetsfördelning</b>", section_heading))
        story.append(Spacer(1, 0.1 * cm))

        img = Image(chart_buf, width=18.8 * cm, height=6.5 * cm)
        story.append(img)
        story.append(Spacer(1, 0.25 * cm))

    # GUIDE + REKOMMENDATIONER: Mycket tydligt, större text 
    
    guide_html = (
        "<b style='font-size:11pt;'>Så tolkar du diagrammet:</b><br/><br/>"
        "Kurvan visar hur sannolika olika månadskostnader är. "
        "Den högsta punkten är ditt mest troliga utfall.<br/><br/>"
        "• <b>P95-linjen (röd):</b> I 95 av 100 fall blir kostnaden inte högre än detta. "
        "Om du klarar den kostnaden har du mycket goda marginaler.<br/><br/>"
        "• <b>Låg risk:</b> Din budget ligger väl över den röda linjen.<br/><br/>"
        "• <b>Hög risk:</b> Den röda linjen ligger nära eller över din maxbudget."
    )

    # Mycket tydliga åtgärder: Stora, fetmarkerade, lätta att läsa
    actions_html = "<b style='font-size:11pt;'>Rekommenderade åtgärder:</b><br/><br/>"
    if recommended_actions:
        actions_html += "<br/><br/>".join(
            [f"<b style='font-size:10pt;'>• {action}</b>" for action in recommended_actions]
        )

    bottom_grid_data = [
        [
            Paragraph(guide_html, guide_style),
            Paragraph(actions_html, guide_style)
        ]
    ]
    bottom_table = Table(bottom_grid_data, colWidths=[11.0 * cm, 8.2 * cm])
    bottom_table.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('PADDING', (0, 0), (-1, -1), 0),
    ]))
    story.append(bottom_table)
    story.append(Spacer(1, 0.35 * cm))

        
    # FOOTER / DISCLAIMER: Tydlig men inte dominant
    
    disclaimer_text = (
        "<b>Observera:</b> Denna rapport är ett beslutsstöd baserat på schabloner och antaganden. "
        "Den är inte en garanti för framtida kostnader och ska inte användas som ensam grund för kreditbeslut."
    )
    story.append(HRFlowable(width="100%", thickness=0.5, color=TEXT_MUTED, spaceBefore=6, spaceAfter=4))
    story.append(Paragraph(disclaimer_text, subtitle_style))

    doc.build(story)
    pdf_buf.seek(0)
    return pdf_buf