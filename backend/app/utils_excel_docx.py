import io
from typing import Any, Dict
import pandas as pd
from docx import Document


def build_docx_summary(parts_text: str) -> bytes:
    doc = Document()
    doc.add_heading("Cost Summary", level=1)
    doc.add_paragraph(parts_text)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def build_excel_cost_breakdown(projects_df: pd.DataFrame, projects: Dict[str, Any],
                              subcategories_df_fn, main_costtypes_df_fn, children_df_fn) -> bytes:
    buffer = io.BytesIO()
    df_projects_sorted = projects_df.sort_values(by="difference_abs", ascending=False)

    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        df_projects_sorted.to_excel(writer, sheet_name="Projects", index=False)

        for job_no, proj in projects.items():
            df_costlines = subcategories_df_fn(proj)
            df_main_types = main_costtypes_df_fn(proj)
            df_children = children_df_fn(proj)

            if not df_main_types.empty:
                df_main_types.sort_values("difference", ascending=False).to_excel(
                    writer, sheet_name=f"{job_no}_main_types"[:31], index=False
                )
            if not df_costlines.empty:
                df_costlines.sort_values("difference", ascending=False).to_excel(
                    writer, sheet_name=f"{job_no}_costlines"[:31], index=False
                )
            if not df_children.empty:
                df_children.sort_values("difference", ascending=False).to_excel(
                    writer, sheet_name=f"{job_no}_children"[:31], index=False
                )

    return buffer.getvalue()
