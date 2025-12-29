from __future__ import annotations
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from fastapi import HTTPException, Query
from typing import Any, Dict
import pandas as pd
from app.db import db_session
from app.utils import hand_crafted_summary_markdown
from app.pipeline import query_batch_to_df  
from app.services.overall_summary import render_overall_summary_to
from .schemas import ChatRequest, FiltersResponse, RunAnalysisRequest
from .utils_excel_docx import build_docx_summary, build_excel_cost_breakdown


from .pipeline import (
    chat_call,
    children_df,
    get_filter_options,
    main_costtypes_df,
    make_periods,
    period_to_label,
    projects_to_dataframe,
    query_batch_to_df,
    run_forecast_pipeline_json,
    subcategories_df,
)
app = FastAPI(title="Finance Cost Monitoring API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/filters", response_model=FiltersResponse)
def filters():
    with db_session() as db:
        periods, projects = get_filter_options(db)
    periods = [i for i in periods if isinstance(i, str) and len(i) == 6 and i.isdigit()]
    if not periods:
        raise HTTPException(status_code=500, detail="No valid periods returned by get_filter_options().")
    period_options = make_periods(start_ym=min(periods), end_ym=max(periods))
    return FiltersResponse(periods=period_options, projects=projects)


@app.post("/api/run")
def run(req: RunAnalysisRequest):
    if int(req.to_period) < int(req.from_period):
        raise HTTPException(status_code=400, detail="To period must be the same as or after From period.")
    try:
        result = run_forecast_pipeline_json(req.from_period, req.to_period, req.project_no, req.metric)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Run failed: {e}")
    projects = result.get("projects", {})
    projects_df = projects_to_dataframe(projects, req.metric)
    if projects_df.empty:
        raise HTTPException(status_code=404, detail="No projects returned in result.")
    period1_label = str(projects_df["period1"].iloc[0])
    period2_label = str(projects_df["period2"].iloc[0])
    return {
        "result": result,
        "projects_df": projects_df.to_dict(orient="records"),
        "period1_label": period1_label,
        "period2_label": period2_label,
    }

@app.get("/api/overall_summary")
def overall_summary(
    from_period: str = Query(..., description="YYYYMM"),
    to_period: str = Query(..., description="YYYYMM"),
    metric: str = Query(..., description="forecast_costs_at_completion | ytd_actual"),
) -> Dict[str, Any]:
    try:
        with db_session() as db:
            df_from = query_batch_to_df(db, from_period)
            df_to = query_batch_to_df(db, to_period)
        if not isinstance(df_from, pd.DataFrame) or not isinstance(df_to, pd.DataFrame):
            raise ValueError("DB query did not return DataFrames")
        return render_overall_summary_to(
            df_from=df_from,
            df_to=df_to,
            metric=metric,
            from_period=from_period,
            to_period=to_period,
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"overall_summary failed: {e}")

@app.get("/api/project_breakdown")
def project_breakdown(from_period: str, to_period: str, project_no: int, metric: str):
    result = run_forecast_pipeline_json(from_period, to_period, project_no, metric)
    projects = result.get("projects", {})
    job_no = list(projects.keys())[0]
    proj = projects[job_no]
    summary_markdown = hand_crafted_summary_markdown(projects, metric)
    return {
        "main": main_costtypes_df(proj).to_dict(orient="records"),
        "sub": subcategories_df(proj).to_dict(orient="records"),
        "children": children_df(proj).to_dict(orient="records"),
        "trajectory": proj.get("costline_increases_trajectory", []),
        "meta": proj.get("project_meta", {}),
        "total": proj.get(f"total_{metric}", {}),
        "summary_markdown": summary_markdown
    }


@app.post("/api/chat")
def chat(req: ChatRequest):
    try:
        answer = chat_call(req.user_input, req.system_prompt)
        return {"answer": answer}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/download/docx")
def download_docx(parts: str):
    data = build_docx_summary(parts)
    return Response(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": 'attachment; filename="Analysis.docx"'},
    )


@app.post("/api/download/xlsx")
def download_xlsx(payload: dict):
    try:
        projects_df = payload["projects_df"]
        projects = payload["projects"]
    except Exception:
        raise HTTPException(status_code=400, detail="Payload must include projects_df and projects.")

    import pandas as pd
    df = pd.DataFrame(projects_df)
    data = build_excel_cost_breakdown(df, projects, subcategories_df, main_costtypes_df, children_df)
    return Response(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="cost_breakdown.xlsx"'},
    )
