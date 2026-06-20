"""Report generation: executive PDF, ROI/segmentation reports, CSV/Excel, PPTX.

All libraries are free. Generated files are written to REPORTS_DIR and returned
as paths the API serves for download.
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd
from sqlalchemy.orm import Session

from app.core.config import REPORTS_DIR
from app.db import models
from app.services import analytics_service


def _ts() -> str:
    return datetime.utcnow().strftime("%Y%m%d_%H%M%S")


# ---- Tabular exports -------------------------------------------------------

def customers_dataframe(db: Session) -> pd.DataFrame:
    rows = db.query(models.Customer).all()
    return pd.DataFrame([{
        "external_id": c.external_id, "age": c.age, "gender": c.gender,
        "country": c.country, "favorite_category": c.favorite_category,
        "clv": c.clv, "avg_order_value": c.avg_order_value,
        "health_score": c.health_score, "status": c.status,
    } for c in rows])


def export_csv(db: Session) -> Path:
    df = customers_dataframe(db)
    path = REPORTS_DIR / f"customers_{_ts()}.csv"
    df.to_csv(path, index=False)
    return path


def export_excel(db: Session) -> Path:
    path = REPORTS_DIR / f"segmentation_{_ts()}.xlsx"
    customers = customers_dataframe(db)
    dist = analytics_service.segment_distribution(db)
    seg_df = pd.DataFrame(list(dist.items()), columns=["segment", "customers"])
    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        customers.to_excel(writer, sheet_name="Customers", index=False)
        seg_df.to_excel(writer, sheet_name="Segments", index=False)
        kpis = analytics_service.kpi_snapshot(db)
        pd.DataFrame([kpis]).to_excel(writer, sheet_name="KPIs", index=False)
    return path


# ---- Executive PDF ---------------------------------------------------------

def export_executive_pdf(db: Session) -> Path:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import (
        Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
    )

    path = REPORTS_DIR / f"executive_report_{_ts()}.pdf"
    doc = SimpleDocTemplate(str(path), pagesize=A4, title="Executive Report")
    styles = getSampleStyleSheet()
    story: list[Any] = []

    dash = analytics_service.build_dashboard(db, with_llm=True)
    story.append(Paragraph("Customer Intelligence — Executive Report", styles["Title"]))
    story.append(Paragraph(datetime.utcnow().strftime("Generated %Y-%m-%d %H:%M UTC"),
                           styles["Normal"]))
    story.append(Spacer(1, 14))

    story.append(Paragraph("Executive Summary", styles["Heading2"]))
    story.append(Paragraph(dash.get("executive_summary", ""), styles["Normal"]))
    story.append(Spacer(1, 12))

    story.append(Paragraph("Key Metrics", styles["Heading2"]))
    kpi_rows = [["Metric", "Value"]] + [[k, str(v)] for k, v in dash["kpis"].items()]
    kpi_table = Table(kpi_rows, hAlign="LEFT")
    kpi_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1f2937")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
    ]))
    story.append(kpi_table)
    story.append(Spacer(1, 12))

    story.append(Paragraph("Segment Distribution", styles["Heading2"]))
    seg_rows = [["Segment", "Customers"]] + [
        [k, str(v)] for k, v in dash["segment_distribution"].items()]
    seg_table = Table(seg_rows, hAlign="LEFT")
    seg_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2563eb")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
    ]))
    story.append(seg_table)
    story.append(Spacer(1, 12))
    story.append(Paragraph(
        "All campaign budget decisions require human approval. This platform "
        "recommends actions and never autonomously spends advertising budget.",
        styles["Italic"]))

    doc.build(story)
    return path


# ---- PowerPoint-ready summary ----------------------------------------------

def export_pptx(db: Session) -> Path:
    from pptx import Presentation
    from pptx.util import Pt

    path = REPORTS_DIR / f"summary_{_ts()}.pptx"
    prs = Presentation()
    dash = analytics_service.build_dashboard(db, with_llm=True)

    # Title slide
    slide = prs.slides.add_slide(prs.slide_layouts[0])
    slide.shapes.title.text = "Customer Intelligence Summary"
    slide.placeholders[1].text = datetime.utcnow().strftime("Dr. Theiss Naturwaren — %Y-%m-%d")

    # KPI slide
    slide = prs.slides.add_slide(prs.slide_layouts[1])
    slide.shapes.title.text = "Key Metrics"
    tf = slide.placeholders[1].text_frame
    tf.text = next(iter([f"{k}: {v}" for k, v in dash["kpis"].items()]), "No data")
    for k, v in list(dash["kpis"].items())[1:]:
        p = tf.add_paragraph()
        p.text = f"{k}: {v}"
        p.font.size = Pt(18)

    # Summary slide
    slide = prs.slides.add_slide(prs.slide_layouts[1])
    slide.shapes.title.text = "Executive Summary"
    slide.placeholders[1].text_frame.text = dash.get("executive_summary", "")

    prs.save(str(path))
    return path
