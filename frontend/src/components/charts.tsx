import React, { useMemo } from "react";
import { Box, Typography } from "@mui/material";
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  BarChart,
  Bar,
  Legend,
} from "recharts";

type SlopePoint = {
  job_no: string;
  description?: string;
  client?: string;
  period: string;
  metric_value: number;
};

type BarRow = {
  // for your cases: category, subcategory, etc.
  [key: string]: any;
  difference: number;
  file1_metric?: number;
  file2_metric?: number;
};

function num(v: any): number {
  const n = Number(v);
  return Number.isFinite(n) ? n : 0;
}

function truncate(s: any, max = 45) {
  const str = String(s ?? "");
  return str.length > max ? str.slice(0, max - 1) + "…" : str;
}

function formatMillions(v: any) {
  const n = num(v);
  // your UI says values are in millions
  return n.toLocaleString(undefined, { maximumFractionDigits: 2 });
}

function CustomTooltip({ active, payload, label }: any) {
  if (!active || !payload || !payload.length) return null;
  return (
    <div style={{ background: "white", border: "1px solid #e5e7eb", padding: 10 }}>
      <div style={{ fontWeight: 700, marginBottom: 6 }}>{label}</div>
      {payload.map((p: any, idx: number) => (
        <div key={idx} style={{ marginBottom: 4 }}>
          <span style={{ fontWeight: 600 }}>{p.name}:</span>{" "}
          <span>{formatMillions(p.value)}</span>
        </div>
      ))}
    </div>
  );
}

export function SlopeChart(props: {
  projectsDf: Array<any>;
  period1Label: string;
  period2Label: string;
  metricLabel: string;
}) {
  const { projectsDf, period1Label, period2Label, metricLabel } = props;

  // Build dataset: 2 points per job for line chart
  // But Recharts line wants: x-axis points, each with job series values.
  // So we create:
  // [
  //   { period: period1Label, "2301": 1.2, "2208": 0.8, ... },
  //   { period: period2Label, "2301": 1.9, "2208": 1.1, ... }
  // ]
  const { data, seriesKeys, metaByJob } = useMemo(() => {
    const seriesKeys: string[] = [];
    const metaByJob: Record<string, { description?: string; client?: string }> = {};

    for (const r of projectsDf) {
      const job = String(r.job_no);
      if (!seriesKeys.includes(job)) seriesKeys.push(job);
      metaByJob[job] = { description: r.description, client: r.client };
    }

    const row1: any = { period: period1Label };
    const row2: any = { period: period2Label };

    for (const r of projectsDf) {
      const job = String(r.job_no);
      row1[job] = num(r.file1_metric);
      row2[job] = num(r.file2_metric);
    }

    return { data: [row1, row2], seriesKeys, metaByJob };
  }, [projectsDf, period1Label, period2Label]);

  // Tooltip that shows job_no + description/client (like your Vega tooltip)
  const tooltipFormatter = (value: any, name: any) => {
    const meta = metaByJob[String(name)] || {};
    const extra = [meta.description, meta.client].filter(Boolean).join(" | ");
    const label = extra ? `${name} — ${extra}` : String(name);
    return [formatMillions(value), label];
  };

  return (
    <div style={{ width: "100%", height: 450 }}>
      <ResponsiveContainer>
        <LineChart data={data} margin={{ top: 10, right: 30, left: 10, bottom: 10 }}>
          <CartesianGrid strokeDasharray="3 3" />
          <XAxis dataKey="period" />
          <YAxis tickFormatter={formatMillions} />
          <Tooltip formatter={tooltipFormatter} />
          {/* You set legend null in Vega; keep legend hidden */}
          {/* <Legend /> */}

          {seriesKeys.map((job) => (
            <Line
              key={job}
              type="linear"
              dataKey={job}
              dot={true}
              strokeWidth={3}
              isAnimationActive={false}
            />
          ))}
        </LineChart>
      </ResponsiveContainer>

      <div style={{ marginTop: 8, fontSize: 12, opacity: 0.75 }}>
        {metricLabel}
      </div>
    </div>
  );
}

export function HorizontalDiffBarChart(props: {
  rows: BarRow[];
  yField: string;
  title: string;
  height?: number;
}) {
  const { rows, yField, title, height = 420 } = props;

  const data = useMemo(() => {
    return [...rows]
      .map(r => ({ ...r, difference: num(r.difference), __label: String(r[yField] ?? "") }))
      .sort((a, b) => num(b.difference) - num(a.difference));
  }, [rows, yField]);

  return (
    <Box sx={{ width: "100%", height }}>
      <Typography fontWeight={700} mb={1}>{title}</Typography>

      <ResponsiveContainer width="100%" height="100%">
        <BarChart
          layout="vertical"
          data={data}
          margin={{ top: 10, right: 30, left: 140, bottom: 10 }}
        >
          <CartesianGrid strokeDasharray="3 3" />
          <XAxis type="number" tickFormatter={formatMillions} />
          <YAxis
            type="category"
            dataKey="__label"
            width={140}
            tickFormatter={(v) => truncate(v, 30)}
          />
          <Tooltip content={CustomTooltip} />
          <Bar dataKey="difference" isAnimationActive={false} />
        </BarChart>
      </ResponsiveContainer>
    </Box>
  );
}
