from __future__ import annotations

from typing import Any, Dict, List
import pandas as pd
from ..utils import (
    period_to_label,
    preprocess_df_collapse_projects,
)
from ..pipeline import combine_projects_rows
from ..constants import projects_list, metric_map


_PREP_CACHE: Dict[str, pd.DataFrame] = {}


def render_overall_summary_to(
    df_from: pd.DataFrame,
    df_to: pd.DataFrame,
    metric: str,
    from_period: str,
    to_period: str,
) -> Dict[str, Any]:
   
    key_cols = ["iProjYear", "cSegment", "cPeriod", "TYP", "cType"]  # :contentReference[oaicite:6]{index=6}
    if metric not in metric_map:
        raise KeyError(f"Unknown metric '{metric}'. Valid: {sorted(metric_map.keys())}")

    metric_col = metric_map[metric]
    to_period_lbl = period_to_label(str(to_period))
    from_period_lbl = period_to_label(str(from_period))
    col_to, col_from = f"{metric}_{to_period_lbl}", f"{metric}_{from_period_lbl}"

    def prep(d: pd.DataFrame, metric_col_name: str, to_hash: str) -> pd.DataFrame:
        cached = _PREP_CACHE.get(to_hash)
        if cached is not None:
            return cached.copy()

        dd = combine_projects_rows(
            d,
            project_groups=projects_list,
            key_cols=key_cols,
            sum_cols=metric_col_name,
        )
        out = preprocess_df_collapse_projects(dd, metric_col_name)
        _PREP_CACHE[to_hash] = out.copy()
        return out

    a = (
        prep(df_to, metric_col, to_hash=f"FROM::{to_period_lbl}::{metric_col}")
        .rename(columns={metric_col: col_to})
        .set_index("iProjNo")
    )

    b = (
        prep(df_from, metric_col, to_hash=f"FROM::{from_period_lbl}::{metric_col}")
        .rename(columns={metric_col: col_from})
        .set_index("iProjNo")[[col_from]]
    )
    out = (
        a.join(b, how="outer")
        .reset_index()
        .rename(columns={"iProjNo": "Project", "cProjDesc": "Project Name", "cClientDesc": "Client"})
    )

    out[[col_to, col_from]] = out[[col_to, col_from]].div(1000.0)
    out["difference"] = out[col_to].fillna(0.0) - out[col_from].fillna(0.0)

    out = (
        out.dropna(subset=out.columns)
           .sort_values("difference", ascending=False, kind="mergesort")
           .reset_index(drop=True)
    )

    if out.empty:
        return {
            "title": "Overall Summary - Leaderboard",
            "warning": f"No comparable projects found between {from_period_lbl.upper()} and {to_period_lbl.upper()}.",
            "table": {"columns": [], "rows": []},
            "meta": {
                "from_period_label": from_period_lbl,
                "to_period_label": to_period_lbl,
                "metric": metric,
                "metric_col": metric_col,
            },
        }

    top = out.iloc[0]
    info = (
        f"Highest Costs Incurred from {from_period_lbl.upper()} to {to_period_lbl.upper()} "
        f"for Project {top['Project']}: {top.get('Project Name','')}"
    )

    numeric_cols = ["difference", col_from, col_to]
    out[numeric_cols] = out[numeric_cols].round(3)

    return {
        "title": "Overall Summary - Leaderboard",
        "info": info,
        "table": {
            "columns": list(out.columns),
            "rows": out.to_dict(orient="records"),
        },
        "meta": {
            "from_period_label": from_period_lbl,
            "to_period_label": to_period_lbl,
            "metric": metric,
            "metric_col": metric_col,
            "col_from": col_from,
            "col_to": col_to,
        },
    }
