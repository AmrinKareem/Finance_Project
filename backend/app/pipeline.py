from __future__ import annotations
import os
import sys
import json
from datetime import datetime
import tempfile
import requests
import pandas as pd
from pathlib import Path
from collections import defaultdict
from typing import Dict, List, Tuple, Any
from sqlalchemy.orm import Session
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from .sql import base_sql
from .db import db_session
from .utils import _first_nonempty, _longest_nonempty, _to_number, _group_by_job, _load_rows, _normalize_project_groups, merge_or_longest, safe_str, safe_num, period_to_label
from .config import settings
from .constants import projects_list, metric_map
from sqlalchemy import text

sql = "SET NOCOUNT ON;\n" + base_sql

def make_periods(start_ym="201901", end_ym=None):
    """Returns list like ['201901','201902',...], inclusive."""
    if end_ym is None:
        end_ym = datetime.today().strftime("%Y%m")

    start = datetime.strptime(start_ym, "%Y%m")
    end = datetime.strptime(end_ym, "%Y%m")

    periods = []
    y, m = start.year, start.month
    while (y < end.year) or (y == end.year and m <= end.month):
        periods.append(f"{y}{m:02d}")
        m += 1
        if m == 13:
            m = 1
            y += 1
    return periods

def get_filter_options(db):

    try:
        periods_sql = text("""
            SELECT DISTINCT cPeriod
            FROM Nibis.dbo.AC_JcPackageDt WITH (NOLOCK)
        """)
        periods = [row[0] for row in db.execute(periods_sql).fetchall()]

        projects_sql = text("""
            SELECT DISTINCT iProjNo
            FROM Nibis.dbo.AC_JcPackageDt WITH (NOLOCK)
        """)
        projects = [row[0] for row in db.execute(projects_sql).fetchall()]
        db.commit()  
    except Exception as e:
        db.rollback()
    return periods, projects


def compute_forecast_diff(path_to_jsons: List[str], metric: str) -> Dict[str, Any]:
    if not isinstance(path_to_jsons, (list, tuple)) or len(path_to_jsons) != 2:
        raise ValueError("Provide exactly two JSON file paths: [path_file_1, path_file_2].")
    
    p1, p2 = path_to_jsons
    rows1, period1 = _load_rows(p1)
    rows2, period2 = _load_rows(p2)

    proj1 = _group_by_job(rows1)
    proj2 = _group_by_job(rows2)

    all_jobs = set(proj1.keys()) | set(proj2.keys())
    out: Dict[str, Any] = {"projects": {}}

    for job in sorted(all_jobs):
        items1 = proj1.get(job, [])
        items2 = proj2.get(job, [])

        total1 = sum(
            _to_number(r.get(f"Total_{metric}"))
            for r in items1
            if r.get("cost_type") and "revenue" not in str(r.get("cost_type")).lower()
        )
        total2 = sum(
            _to_number(r.get(f"Total_{metric}"))
            for r in items2
            if r.get("cost_type") and "revenue" not in str(r.get("cost_type")).lower()
        )

        # Unified aggregation (keeps cost_type -> parent -> child)
        total_ct1, parent_ct1, child_ct1 = aggregate_costlines_trajectory(items1, metric, exclude_revenue=True)
        total_ct2, parent_ct2, child_ct2 = aggregate_costlines_trajectory(items2, metric, exclude_revenue=True)

        description = _longest_nonempty([r.get("description") for r in items1 + items2]) or ""
        client      = _longest_nonempty([r.get("client") for r in items1 + items2]) or ""

        # -----------------------------
        # B) Increases by MAIN COST TYPE  (cost_type totals)
        # -----------------------------
        cost_types = set(total_ct1.keys()) | set(total_ct2.keys())
        cost_type_blocks = []

        for ct in sorted(cost_types):
            c1 = total_ct1.get(ct, 0.0)
            c2 = total_ct2.get(ct, 0.0)

            # -----------------------------
            # A) Increases by PARENT under this cost type
            # -----------------------------
            parents1 = parent_ct1.get(ct, {}) or {}
            parents2 = parent_ct2.get(ct, {}) or {}
            parent_keys = set(parents1.keys()) | set(parents2.keys())

            parent_blocks = []
            for parent_cat in sorted(parent_keys):
                p1_val = parents1.get(parent_cat, 0.0)
                p2_val = parents2.get(parent_cat, 0.0)

                # -----------------------------
                # C) Increases by CHILD under this parent + cost type
                # -----------------------------
                kids1 = (child_ct1.get(ct, {}).get(parent_cat, {})) or {}
                kids2 = (child_ct2.get(ct, {}).get(parent_cat, {})) or {}
                child_keys = set(kids1.keys()) | set(kids2.keys())

                child_blocks = []
                for child_cat in sorted(child_keys):
                    v1_child = kids1.get(child_cat, 0.0)
                    v2_child = kids2.get(child_cat, 0.0)
                    child_blocks.append({
                        "category": child_cat,
                        "file1_metric": v1_child,
                        "file2_metric": v2_child,
                        "difference": v2_child - v1_child,
                    })

                parent_blocks.append({
                    "category": parent_cat,
                    "file1_metric": p1_val,
                    "file2_metric": p2_val,
                    "difference": p2_val - p1_val,
                    "children": sorted(child_blocks, key=lambda x: x["difference"], reverse=True),
                })

            cost_type_blocks.append({
                "category": ct,
                "file1_metric": c1,
                "file2_metric": c2,
                "difference": c2 - c1,
                "subcategories": sorted(parent_blocks, key=lambda x: x["difference"], reverse=True),
            })

        out["projects"][job] = {
            "project_meta": {
                "description": description,
                "client": client,
            },
            f"total_{metric}": {
                "period1": period1,
                "period2": period2,
                "file1": total1,
                "file2": total2,
                "difference": total2 - total1
            },

            "costline_increases_trajectory": sorted(
                cost_type_blocks, key=lambda x: x["difference"], reverse=True
            )
        }

    return out

def aggregate_costlines_trajectory(
    items: List[Dict[str, Any]], 
    metric: str,
    exclude_revenue: bool = True,
   
) -> Tuple[
    Dict[str, float],                               # total_by_cost_type
    Dict[str, Dict[str, float]],                    # parent_by_cost_type
    Dict[str, Dict[str, Dict[str, float]]],         # child_by_cost_type[parent][child]
    Dict[str, Dict[str, set]]                       # meta
]:
    # 1) totals per cost type
    total_by_cost_type: Dict[str, float] = defaultdict(float)

    # 2) parent totals nested under cost type
    parent_by_cost_type: Dict[str, Dict[str, float]] = defaultdict(lambda: defaultdict(float))

    # 3) child totals nested cost_type -> parent -> child
    child_by_cost_type: Dict[str, Dict[str, Dict[str, float]]] = defaultdict(
        lambda: defaultdict(lambda: defaultdict(float))
    )
    subcats_by_cost_type: Dict[str, set] = defaultdict(set)
    sections_by_parent: Dict[str, set] = defaultdict(set)

    for r in items:
        raw_cost_type = (r.get("cost_type") or "").strip()
        cost_type_lc = raw_cost_type.lower()

        if exclude_revenue and "revenue" in cost_type_lc:
            continue

        section = (r.get("section") or "")
        is_variation_section = "variation" in str(section).lower()

        bucket_cost_type = "70 - variations" if is_variation_section else raw_cost_type.lower() or "uncategorized"
        for cl in (r.get("costLines") or []):
            parent_cat = cl.get("category") if not pd.isna(cl.get("category")) else "Uncategorized"
            parent_fc = _to_number(cl.get(f"{metric}"))
            total_by_cost_type[bucket_cost_type] += parent_fc
            parent_by_cost_type[bucket_cost_type][parent_cat] += parent_fc
            subcats_by_cost_type[parent_cat].add(bucket_cost_type)
            if section:
                sections_by_parent[parent_cat].add(str(section))

            for child in (cl.get("children") or []):
                child_cat = child.get("category") if not pd.isna(child.get("category")) else "Uncategorized"
                child_fc = _to_number(child.get(f"{metric}"))
                child_by_cost_type[bucket_cost_type][parent_cat][child_cat] += child_fc

    return (
        dict(total_by_cost_type),
        {ct: dict(parents) for ct, parents in parent_by_cost_type.items()},
        {ct: {p: dict(ch) for p, ch in parents.items()} for ct, parents in child_by_cost_type.items()}
    )

# =========================================================================================
# SQL batch: identical intent to Streamlit
# =========================================================================================

def _build_sql_batch() -> str:
    if not isinstance(base_sql, str) or not base_sql.strip():
        raise RuntimeError("base_sql is missing. Paste it from your original project.")
    return "SET NOCOUNT ON;\n" + base_sql

sql = _build_sql_batch()

# =========================================================================================
# 1) PIPELINE (ported from your Streamlit file)
# =========================================================================================


def filter_by_project(df: pd.DataFrame, projno):
    try:
        if int(projno) == 0:
            return df.reset_index(drop=True)
    except Exception:
        pass

    mask = df["iProjNo_group"].apply(lambda x: str(projno) in [p.strip() for p in str(x).split("&")])
    return df[mask].reset_index(drop=True)



def table_to_nested_json(df: pd.DataFrame, projno) -> Dict[str, List[Dict[str, Any]]]:
    req = [
        "iProjNo_group","iProjNo","cSegment","iProjYear","cPackage","cPeriod","cElementCode","TYP","cType",
        "rForecast","rYearAct","cSubDesc2","cSubDesc3","cClient","cProjDesc","cProjMgr","cClientDesc","cMajorDesc","cBookDesc"
    ]
    miss = [c for c in req if c not in df.columns]
    if miss:
        raise ValueError(f"Missing required columns in DataFrame: {miss}")

    d = filter_by_project(df[req].copy(), projno)
    d[["rForecast","rYearAct"]] = d[["rForecast","rYearAct"]].applymap(safe_num)
    d["period_label"] = d["cPeriod"].map(period_to_label)
    d["section"] = d["cSegment"].map(safe_str) + " - " + d["cMajorDesc"].map(safe_str)

    entry_keys = ["period_label","iProjNo_group","section","TYP"]
    d = d.sort_values(["period_label","iProjNo_group","section","TYP","cSubDesc2","cSubDesc3"])

    deep = (
        d.groupby(
            entry_keys + ["cSubDesc2","cSubDesc3","cClient","cProjDesc","cProjMgr","cClientDesc","cMajorDesc","cBookDesc"],
            dropna=False
        )[["rForecast","rYearAct"]]
        .sum()
        .reset_index()
    )

    result: Dict[str, List[Dict[str, Any]]] = {}
    for ek, g in deep.groupby(entry_keys, dropna=False):
        period_label, job_no, section, cost_type = ek
        cost_lines = []
        for cat2, g2 in g.groupby("cSubDesc2", dropna=False):
            children = [{
                "category": (safe_str(cat3) or safe_str(cat2)),
                "forecast_costs_at_completion": float(rf),
                "ytd_actual": float(ya),
            } for cat3, rf, ya in g2[["cSubDesc3","rForecast","rYearAct"]].itertuples(index=False, name=None)]

            cost_lines.append({
                "category": safe_str(cat2),
                "forecast_costs_at_completion": float(g2["rForecast"].sum()),
                "ytd_actual": float(g2["rYearAct"].sum()),
                "children": children,
            })

        entry = {
            "job_no": safe_str(job_no),
            "description": safe_str(_longest_nonempty(g["cProjDesc"])),
            "client": safe_str(_longest_nonempty(g["cClientDesc"])),
            "section": safe_str(section),
            "cost_type": safe_str(cost_type),
            "Total_forecast_costs_at_completion": float(sum(x["forecast_costs_at_completion"] for x in cost_lines)),
            "Total_ytd_actual": float(sum(x["ytd_actual"] for x in cost_lines)),
            "costLines": cost_lines,
        }
        result.setdefault(period_label, []).append(entry)

    return result




def combine_projects_rows(df: pd.DataFrame, project_groups: dict, key_cols=None, sum_cols=None) -> pd.DataFrame:
    if key_cols is None:
        key_cols = ["iProjYear","cSegment","cPeriod","TYP","cType"]

    key_cols = list(dict.fromkeys(key_cols))

    req = ["iProjNo"] + key_cols
    miss = [c for c in req if c not in df.columns]
    if miss:
        raise KeyError(f"Missing required columns in df: {miss}")

    out = df.copy()
    proj_to_label = _normalize_project_groups(project_groups)
    out["iProjNo_int"] = pd.to_numeric(out["iProjNo"], errors="coerce").astype("Int64")
    out["iProjNo_group"] = out["iProjNo_int"].map(proj_to_label).fillna(out["iProjNo_int"].astype(str))

    group_cols = ["iProjNo_group"] + key_cols

    if sum_cols is None:
        sum_cols = []
    elif isinstance(sum_cols, str):
        sum_cols = [sum_cols]

    def first_nonnull(s: pd.Series):
        s = s.dropna()
        return s.iloc[0] if len(s) else pd.NA

    agg = {c: "sum" for c in sum_cols if c in out.columns}
    for c in out.columns:
        if c in group_cols or c in agg or c == "iProjNo_int":
            continue
        agg[c] = first_nonnull

    combined = out.groupby(group_cols, dropna=False, as_index=False, sort=False).agg(agg)
    combined = combined[combined["cType"] == "F"]
    if combined.empty:
        return combined

    combined["cSubDesc2"] = combined["cSubDesc2"].replace("", pd.NA)
    combined["cSubDesc3"] = combined["cSubDesc3"].replace("", pd.NA).fillna(combined["cSubDesc2"])
    major = combined["cMajorDesc"].fillna("").astype(str)
    combined.loc[major.str.contains("variation", case=False, na=False), "TYP"] = "70 - Variations"
    combined = combined.loc[
        ~combined["TYP"].fillna("").astype(str).str.contains("Revenue", case=False, na=False)
    ].copy()

    text_cols = [c for c in ["cProjDesc","cBookDesc","cClientDesc","cMainDesc","cClient","cBook","cProjMgr"] if c in combined.columns]
    if text_cols:
        merged = combined.groupby("iProjNo_group", dropna=False)[text_cols].transform(merge_or_longest)
        combined[text_cols] = merged

    return combined


def query_batch_to_df(db: Session, period: str) -> pd.DataFrame:
    params = (period)
    conn = db.connection()
    raw_conn = conn.connection
    cur = raw_conn.cursor()
    cur.execute(sql, params)
    while cur.description is None:
        if not cur.nextset():
            return pd.DataFrame()
    cols = [c[0] for c in cur.description]
    rows = cur.fetchall()
    return pd.DataFrame.from_records(rows, columns=cols)


def run_forecast_pipeline_json(from_period: str, to_period: str, project_no: int, metric: str) -> dict:
    with db_session() as db:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmpdir_p = Path(tmpdir)
            out_paths: List[Path] = []
            for period in [from_period, to_period]:
                df = query_batch_to_df(db, period)
                df = combine_projects_rows(df, project_groups=projects_list, sum_cols=metric_map[metric])
                json_file = table_to_nested_json(df, project_no)
                out_path = tmpdir_p / f"output_{period}_{project_no}.json"
                out_path.write_text(json.dumps(json_file, ensure_ascii=False, indent=2), encoding="utf-8")
                out_paths.append(out_path)
            return compute_forecast_diff(out_paths, metric)


def chat_call(user_input: str, system_prompt: str) -> str:
    prompt = system_prompt + " Question: " + user_input
    r = requests.post(
        settings.LLM_URL,
        data={
            "prompt": prompt,
            "temperature": settings.LLM_TEMPERATURE,
            "max_tokens": settings.LLM_MAX_TOKENS,
        },
        headers={"Authorization": f"Bearer {settings.LLM_API_KEY}"},
        timeout=120,
    )
    r.raise_for_status()
    return r.json()["answer"]



def _numericize(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df
    for col in ["file1_metric", "file2_metric", "difference"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0.0)
    return df


def projects_to_dataframe(projects: Dict[str, Any], metric: str) -> pd.DataFrame:
    rows = []
    for job_no, proj in projects.items():
        meta = proj.get("project_meta", {}) or {}
        total = proj.get(f"total_{metric}", {}) or {}
        rows.append({
            "job_no": job_no,
            "description": meta.get("description", ""),
            "client": meta.get("client", ""),
            "period1": total.get("period1", "Previous"),
            "period2": total.get("period2", "Current"),
            "file1_metric": total.get("file1", 0.0) / 1000,
            "file2_metric": total.get("file2", 0.0) / 1000,
            "difference": total.get("difference", 0.0) / 1000,
        })
    df = pd.DataFrame(rows)
    if not df.empty:
        df["difference_abs"] = df["difference"].abs()
    return df


def main_costtypes_df(project: Dict[str, Any]) -> pd.DataFrame:
    traj = project.get("costline_increases_trajectory", []) or []
    df = pd.DataFrame([{
        "category": t.get("category") if not pd.isna(t.get("category")) and str(t.get("category")).strip().lower() != "nan" else "Uncategorized",
        "file1_metric": t.get("file1_metric", 0.0) / 1000,
        "file2_metric": t.get("file2_metric", 0.0) / 1000,
        "difference": t.get("difference", 0.0) / 1000,
    } for t in traj if t.get("category")])
    return _numericize(df)


def subcategories_df(project: Dict[str, Any]) -> pd.DataFrame:
    traj = project.get("costline_increases_trajectory", []) or []
    rows = []
    for t in traj:
        parent_val = t.get("category")
        parent = "Uncategorized" if pd.isna(parent_val) or str(parent_val).strip().lower() == "nan" else parent_val
        for s in (t.get("subcategories") or []):
            rows.append({
                "main_cost_type": parent,
                "category": "Uncategorized" if pd.isna(s.get("category")) or str(s.get("category")).strip().lower() == "nan" else s.get("category"),
                "file1_metric": s.get("file1_metric", 0.0) / 1000,
                "file2_metric": s.get("file2_metric", 0.0) / 1000,
                "difference": s.get("difference", 0.0) / 1000,
            })
    return _numericize(pd.DataFrame(rows))


def children_df(project: Dict[str, Any]) -> pd.DataFrame:
    traj = project.get("costline_increases_trajectory", []) or []
    rows = []
    for t in traj:
        parent_main = t.get("category")
        parent_main = "Uncategorized" if pd.isna(parent_main) or str(parent_main).strip().lower() == "nan" else parent_main
        for s in (t.get("subcategories") or []):
            parent_sub = s.get("category") if not pd.isna(s.get("category")) and not str(s.get("category")).strip().lower() == "nan" else "Uncategorized"
            for c in (s.get("children") or []):
                rows.append({
                    "main_cost_type": parent_main,
                    "subcategory": parent_sub,
                    "category": c.get("category") if not pd.isna(c.get("category")) and not str(c.get("category")).strip().lower() == "nan" else "Uncategorized",
                    "file1_metric": c.get("file1_metric", 0.0) / 1000,
                    "file2_metric": c.get("file2_metric", 0.0) / 1000,
                    "difference": c.get("difference", 0.0) / 1000,
                })
    return _numericize(pd.DataFrame(rows))
