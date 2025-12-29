import calendar
from typing import Any, Dict, List, Tuple, Iterable, Union, Optional
import json
import pandas as pd
from collections import defaultdict
import os

def period_to_label(cperiod: Any) -> str:
    """
    Converts cPeriod like 201901 (YYYYMM) -> 'january-2019'
    """
    if pd.isna(cperiod):
        return "unknown-period"
    s = str(int(cperiod))
    if len(s) != 6:
        return s.lower()
    year = int(s[:4])
    month = int(s[4:6])
    month_name = calendar.month_name[month].lower()
    return f"{month_name}-{year}"


def safe_str(x: Any) -> str:
    return "" if pd.isna(x) else str(x).strip()


def safe_num(x: Any) -> float:
    if pd.isna(x) or x == "":
        return 0.0
    try:
        return float(x)
    except Exception:
        return 0.0

def _load_rows(path: str) -> Tuple[List[Dict[str, Any]], str]:
    """Load the array of rows under the (unknown) top-level period key, or the file is already an array."""
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    if isinstance(data, list):
        return data, "unknown"

    if isinstance(data, dict):
        # Try direct period-style keys first (e.g., 'jun-2025' or 'june-2025'); otherwise take first key
        for k in list(data.keys()):
            v = data.get(k)
            if isinstance(v, list):
                return v, k
        # Fallback: no list found -> malformed
        raise ValueError(f"{os.path.basename(path)}: expected an array under a top-level period key.")
    raise ValueError(f"{os.path.basename(path)}: unsupported JSON structure.")

def _group_by_job(rows: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
    by_job: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for r in rows:
        job = str(r.get("job_no") or r.get("no") or "").strip()
        if job:
            by_job[job].append(r)
    return by_job

def _longest_nonempty(values: Union[pd.Series, Iterable]) -> Optional[str]:
    s = pd.Series(values)  # <-- as in your file
    s = (
        s.dropna()
         .astype(str)
         .map(str.strip)
         .replace("", pd.NA)
         .dropna()
    )
    if s.empty:
        return None
    return s.loc[s.str.len().idxmax()]


def _first_nonempty(series: pd.Series):
    s = series.dropna()
    if s.empty:
        return None
    s = s.astype(str).map(lambda x: x.strip()).replace("", pd.NA).dropna()
    return None if s.empty else s.iloc[0]


def _normalize_project_groups(project_groups: dict) -> dict[int, str]:
    proj_to_label, seen_groups = {}, set()

    for members in project_groups.values():
        if members is None:
            continue
        mem = members if isinstance(members, (list, tuple, set)) else [members]
        mem_sorted = tuple(sorted({int(x) for x in mem}))
        if not mem_sorted or mem_sorted in seen_groups:
            continue
        seen_groups.add(mem_sorted)

        label = " & ".join(map(str, mem_sorted))
        for p in mem_sorted:
            prev = proj_to_label.get(p)
            if prev is not None and prev != label:
                raise ValueError(f"Project {p} appears in multiple groups: {prev} vs {label}")
            proj_to_label[p] = label

    return proj_to_label

def preprocess_df_collapse_projects(df_all: pd.DataFrame, sum_col: str) -> pd.DataFrame:
    req = {"iProjNo_group", "iProjYear", "cProjDesc", "cClientDesc", sum_col}
    miss = req.difference(df_all.columns)
    if miss:
        raise KeyError(f"Missing required columns: {sorted(miss)}")

    df = df_all[["iProjNo_group","iProjYear","cProjDesc","cClientDesc",sum_col]].copy()
    df[sum_col] = pd.to_numeric(df[sum_col], errors="coerce").fillna(0.0)

    return (
        df.groupby("iProjNo_group", dropna=False, sort=False)
          .agg(
              iProjYear=("iProjYear", _first_nonempty),
              cProjDesc=("cProjDesc", _longest_nonempty),
              cClientDesc=("cClientDesc", _longest_nonempty),
              **{sum_col: (sum_col, "sum")},
          )
          .reset_index()
          .rename(columns={"iProjNo_group": "iProjNo"})
    )

def merge_or_longest(s: pd.Series):
    vals = (
        s.dropna().astype(str).str.strip()
         .replace("", pd.NA).dropna()
         .unique()
    )
    if len(vals) == 0:
        return pd.NA
    if len(vals) == 1:
        return vals[0]
    return " & ".join(vals)



def _to_number(x: Any) -> float:
    try:
        if isinstance(x, str):
            x = x.strip()
        n = float(x)
        if n != n:  # NaN
            return 0.0
        return n
    except Exception:
        return 0.0
    
def hand_crafted_summary_markdown(EAC_cost_change, metric) -> str:
    """
    LLM-friendly Markdown summary.
    - Uses stable headings + bullet hierarchy.
    - Includes a compact 'Key numbers' block for easy extraction.
    - Skips lines with difference == 0.
    """
    md_parts = []
    md_parts.append(f"{metric} Change Summary\n")

    for job_no, proj in (EAC_cost_change or {}).items():
        meta = proj.get("project_meta", {}) or {}
        desc = meta.get("description", "N/A")

        total = proj.get("total_{metric}", {}) or {}
        p1 = total.get("period1", "P1")
        p2 = total.get("period2", "P2")
        f1_total = float(total.get("file1", 0) or 0) / 1000.0
        f2_total = float(total.get("file2", 0) or 0) / 1000.0
        total_diff = float(total.get("difference", 0) or 0) / 1000.0

        direction = "increase" if total_diff >= 0 else "decrease"

        md_parts.append(f"## Job {job_no} — {desc}\n")
        md_parts.append("**Key numbers (million):**\n")
        md_parts.append(f"- **Period 1 ({p1}) total {metric}:** {f1_total:,.2f}\n")
        md_parts.append(f"- **Period 2 ({p2}) total {metric}:** {f2_total:,.2f}\n")
        md_parts.append(f"- **Change ({p1} → {p2}):** {total_diff:,.2f} ({direction})\n")

        md_parts.append("\n### Costline drivers\n")

        costlines_main = proj.get("costline_increases_trajectory", []) or []
        any_driver = False

        for cl in costlines_main:
            diff = float(cl.get("difference", 0) or 0)
            if diff == 0:
                continue

            any_driver = True
            cat = cl.get("category", "N/A")
            f1 = float(cl.get("file1_metric", 0) or 0) / 1000.0
            f2 = float(cl.get("file2_metric", 0) or 0) / 1000.0
            d  = diff / 1000.0
            change = "increase" if d >= 0 else "decrease"

            md_parts.append(f"- **Main cost type: {cat}** — {f1:,.2f} → {f2:,.2f} (**{d:,.2f} {change}**)\n")

            subcats = cl.get("subcategories", []) or []
            for sc in subcats:
                sc_diff = float(sc.get("difference", 0) or 0)
                if sc_diff == 0:
                    continue

                sc_cat = sc.get("category", "N/A")
                sc_f1 = float(sc.get("file1_metric", 0) or 0) / 1000.0
                sc_f2 = float(sc.get("file2_metric", 0) or 0) / 1000.0
                sc_d  = sc_diff / 1000.0
                sc_change = "increase" if sc_d >= 0 else "decrease"

                md_parts.append(f"  - Subcategory: **{sc_cat}** — {sc_f1:,.2f} → {sc_f2:,.2f} (**{sc_d:,.2f} {sc_change}**)\n")

                children = sc.get("children", []) or []
                # Only show sub-sub heading if there are non-zero children
                nonzero_children = [c for c in children if float(c.get("difference", 0) or 0) != 0]
                if nonzero_children:
                    for ch in nonzero_children:
                        ch_cat = ch.get("category", "N/A")
                        ch_f1 = float(ch.get("file1_metric", 0) or 0) / 1000.0
                        ch_f2 = float(ch.get("file2_metric", 0) or 0) / 1000.0
                        ch_d  = float(ch.get("difference", 0) or 0) / 1000.0
                        ch_change = "increase" if ch_d >= 0 else "decrease"
                        md_parts.append(f"    - Sub-sub: {ch_cat} — {ch_f1:,.2f} → {ch_f2:,.2f} (**{ch_d:,.2f} {ch_change}**)\n")

        if not any_driver:
            md_parts.append("- No costline-level changes detected (all differences were 0).\n")

        md_parts.append("\n---\n")

    return "".join(md_parts)

