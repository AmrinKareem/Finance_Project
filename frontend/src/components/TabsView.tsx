import {Table, TableBody, TableCell, TableContainer, TableHead, TableRow, Chip} from "@mui/material";
import React, { useMemo, useState, useEffect } from "react";
import { Box, Button, Divider, FormControl, InputLabel, MenuItem, Select, Typography, Alert, Paper } from "@mui/material";
import type { Metric } from "../types";
import { chat, downloadDocx, downloadXlsx, fetchProjectBreakdown, fetchOverallSummary} from "../api";
import { SlopeChart, HorizontalDiffBarChart } from "./charts";
import ChatBox from "./ChatBox";
import CostTree from "./CostTree";
import type { RunResponse } from "../types"; 



function downloadBlob(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}


export default function TabsView(props: {
  tabIndex: number;
  fromPeriod: string;
  toPeriod: string;
  projectNo: number;
  metric: Metric;
  runResp: RunResponse;
}) {
  const { tabIndex, fromPeriod, toPeriod, projectNo, metric, runResp } = props;
  const projects = runResp.result.projects || {};
  const projectsDf = runResp.projects_df || [];
  const period1Label = runResp.period1_label;
  const period2Label = runResp.period2_label;
  const [overallSummary, setOverallSummary] = useState<any | null>(null);
  const [overallLoading, setOverallLoading] = useState(false);
  const [overallError, setOverallError] = useState<string | null>(null);
  const [mainData, setMainData] = useState<any[] | null>(null);
  const [subData, setSubData] = useState<any[] | null>(null);
  const [data, setData] = useState<any[] | null>(null);
  const [summaryMd, setSummaryMd] = useState<string>("");
  const jobNos: string[] = useMemo(() => projectsDf.map((r: any) => r.job_no), [projectsDf]);
    
  const [selectedJobSummary, setSelectedJobSummary] = useState<string>(jobNos[0] ?? "");
  const [selectedJobMain, setSelectedJobMain] = useState<string>(jobNos[0] ?? "");
  const [selectedJobSub, setSelectedJobSub] = useState<string>(jobNos[0] ?? "");
  const [selectedJobChildren, setSelectedJobChildren] = useState<string>(jobNos[0] ?? "");
  const [selectedJobTree, setSelectedJobTree] = useState<string>(jobNos[0] ?? "");

  const [parentChoice, setParentChoice] = useState<string>("ALL");
  const [mainChoice, setMainChoice] = useState<string>("ALL");
  const [subChoice, setSubChoice] = useState<string>("ALL");

  const [projectBreakdownCache, setProjectBreakdownCache] = useState<Record<string, any>>({});

  async function getBreakdown(jobNo: string) {
    if (projectBreakdownCache[jobNo]) return projectBreakdownCache[jobNo];
    const d = await fetchProjectBreakdown({from_period: fromPeriod, to_period: toPeriod, project_no: projectNo, metric});
    setProjectBreakdownCache(prev => ({ ...prev, [jobNo]: d }));
    return d;
  }


const parentOptions = useMemo(() => {
  if (!subData) return ["ALL"];
  const s = new Set<string>();
  for (const r of subData) s.add(String(r.main_cost_type));
  return ["ALL", ...Array.from(s).sort()];
}, [subData]);

const viewData = useMemo(() => {
  if (!subData) return [];
  return parentChoice === "ALL"
    ? subData
    : subData.filter(r => String(r.main_cost_type) === parentChoice);
}, [subData, parentChoice]);


const mainOpts = useMemo(() => {
    if (!data) return ["ALL"];
    const s = new Set<string>();
    for (const r of data) s.add(r.main_cost_type);
    return ["ALL", ...Array.from(s).sort()];
}, [data]);

const filtered = useMemo(() => {
    if (!data) return [];
    return mainChoice === "ALL" ? data : data.filter(r => r.main_cost_type === mainChoice);
}, [data, mainChoice]);

const subOpts = useMemo(() => {
    const s = new Set<string>();
    for (const r of filtered) s.add(r.subcategory);
    return ["ALL", ...Array.from(s).sort()];
}, [filtered]);

const view = useMemo(() => {
    return subChoice === "ALL" ? filtered : filtered.filter(r => r.subcategory === subChoice);
}, [filtered, subChoice]);

const incomeTax = useMemo(() => {
    if (!data) return [];
    return data.filter(r => String(r.category ?? "").includes("Income Tax"));
}, [data]);

 // Project Summary + DOCX + XLSX + Chat
const project = projects[selectedJobSummary];
const meta = project?.project_meta || {};
const total = project?.[`total_${metric}`] || {};
const parts = runResp.summary_markdown ?? "";
useEffect(() => {
if (!fromPeriod || !toPeriod || !metric) return;

setOverallLoading(true);
setOverallError(null);

fetchOverallSummary({
from_period: fromPeriod,
to_period: toPeriod,
metric,
})
.then(res => setOverallSummary(res))
.catch(err => {
    console.error(err);
    setOverallError("Failed to load overall summary.");
})
.finally(() => setOverallLoading(false));
}, [fromPeriod, toPeriod, metric]);


function n(v: any) {
  const x = Number(v);
  return Number.isFinite(x) ? x : 0;
}

function fmt(v: any) {
  return n(v).toLocaleString(undefined, { maximumFractionDigits: 2 });
}


if (tabIndex === 0) {
  return (
    <Paper sx={{ p: 2 }}>
      <Typography variant="h6" mb={2}>
        Overall Summary – Leaderboard
      </Typography>

      {overallLoading && <Alert severity="info">Loading overall summary…</Alert>}

      {overallError && <Alert severity="error">{overallError}</Alert>}

      {!overallLoading && !overallError && !overallSummary && (
        <Alert severity="info">Run analysis to generate summary.</Alert>
      )}

      {!overallLoading && overallSummary && (
        <>
          {/* === Info === */}
          {overallSummary.info && (
            <Alert severity="info" sx={{ mb: 2 }}>
              {overallSummary.info}
            </Alert>
          )}

          {/* === Period + Metric chips === */}
          <Box display="flex" gap={2} flexWrap="wrap" mb={2}>
            <Chip label={`From: ${overallSummary.meta.from_period_label}`} />
            <Chip label={`To: ${overallSummary.meta.to_period_label}`} />
            <Chip label={`Metric: ${metric}`} />
            <Chip label={`Projects: ${overallSummary.table.rows.length}`} />
          </Box>

          {/* === Empty case === */}
          {overallSummary.table.rows.length === 0 ? (
            <Alert severity="warning">
              {overallSummary.warning ??
                "No comparable projects found for selected periods."}
            </Alert>
          ) : (
            <TableContainer component={Paper} variant="outlined">
              <Table size="small">
                <TableHead>
                  <TableRow>
                    {overallSummary.table.columns.map((c: string) => (
                      <TableCell key={c}>
                        <b>{c}</b>
                      </TableCell>
                    ))}
                  </TableRow>
                </TableHead>

                <TableBody>
                  {overallSummary.table.rows.map((row: any, idx: number) => (
                    <TableRow key={idx} hover>
                      {overallSummary.table.columns.map((c: string) => (
                        <TableCell
                          key={c}
                          align={typeof row[c] === "number" ? "right" : "left"}
                        >
                          {typeof row[c] === "number"
                            ? row[c].toLocaleString(undefined, {
                                maximumFractionDigits: 3,
                              })
                            : String(row[c])}
                        </TableCell>
                      ))}
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </TableContainer>
          )}
        </>
      )}
    </Paper>
  );
}

  if (tabIndex === 1) {

    return (
      <Paper sx={{ p: 2 }}>
        <Typography variant="h6" mb={2}>Project Summary</Typography>

        <FormControl fullWidth sx={{ mb: 2 }}>
          <InputLabel>Selected Project</InputLabel>
          <Select value={selectedJobSummary} label="Selected Project" onChange={(e) => setSelectedJobSummary(String(e.target.value))}>
            {jobNos.map(j => <MenuItem key={j} value={j}>{j}</MenuItem>)}
          </Select>
        </FormControl>

        <Typography><b>{selectedJobSummary} — {meta.description || ""} ({meta.client || ""})</b></Typography>
        <Typography sx={{ mt: 1 }}>
          <b>Project difference:</b> {(total.difference ?? 0) / 1000} million
        </Typography>

        <Box display="flex" gap={2} mt={2}>
          <Button
            variant="outlined"
            onClick={async () => {
              const blob = await downloadDocx(parts);
              downloadBlob(blob, "Analysis.docx");
            }}
          >
            Download Summary
          </Button>

          <Button
            variant="outlined"
            onClick={async () => {
              const blob = await downloadXlsx({ projects_df: projectsDf, projects });
              downloadBlob(blob, `${metric}_diff_${jobNos[0] ?? "project"}.xlsx`);
            }}
          >
            Download Cost Breakdown Report
          </Button>
        </Box>

        <Divider sx={{ my: 3 }} />

        <Typography variant="subtitle1" mb={1}>Slope Chart</Typography>
        <SlopeChart
        projectsDf={projectsDf}
        period1Label={period1Label}
        period2Label={period2Label}
        metricLabel={metric}
        />


        <Divider sx={{ my: 3 }} />

        <Typography variant="subtitle1" mb={1}>Ask Questions about this Project</Typography>
        <ChatBox
          placeholder="Which is the main cost contributor for this project?"
          onSend={async (userInput, messages, setMessages) => {
            const systemPrompt =
              "You are a financial analyst. Use ONLY the provided report context. " +
              "Answer with numbers and name the costline/category.\n\n" +
              "REPORT CONTEXT:\n" + parts;

            const answer = await chat({ user_input: userInput, system_prompt: systemPrompt });
            setMessages([...messages, { role: "assistant", content: answer }]);
          }}
        />
      </Paper>
    );
  }

if (tabIndex === 2) {
  return (
    <Paper sx={{ p: 2 }}>
      <Typography variant="h6" mb={2}>Main Cost Type Breakdown</Typography>

      <FormControl fullWidth sx={{ mb: 2 }}>
        <InputLabel>Selected Project</InputLabel>
        <Select
          value={selectedJobMain}
          label="Selected Project"
          onChange={async (e) => {
            const j = String(e.target.value);
            setSelectedJobMain(j);
            const b = await getBreakdown(j);
            setMainData(b.main);
          }}
        >
          {jobNos.map(j => <MenuItem key={j} value={j}>{j}</MenuItem>)}
        </Select>
      </FormControl>
          <Typography>Rows: {mainData?.length ?? 0}</Typography>

      {!mainData ? (
        <Alert severity="info">Select a project to view.</Alert>
      ) : (
        <>
          <HorizontalDiffBarChart
            rows={mainData}
            yField="category"
            title="Main Cost Type Differences"
            height={520}
          />
          <pre style={{ overflow: "auto" }}>{JSON.stringify(mainData, null, 2)}</pre>
        </>
      )}
    </Paper>
  );
}


 if (tabIndex === 3) {
  return (
    <Paper sx={{ p: 2 }}>
      <Typography variant="h6" mb={2}>Cost Subcategory Breakdown</Typography>

      <FormControl fullWidth sx={{ mb: 2 }}>
        <InputLabel>Selected Project</InputLabel>
        <Select
          value={selectedJobSub}
          label="Selected Project"
          onChange={async (e) => {
            const j = String(e.target.value);
            setSelectedJobSub(j);
            const b = await getBreakdown(j);
            setSubData(b.sub);
            setParentChoice("ALL");
          }}
        >
          {jobNos.map(j => <MenuItem key={j} value={j}>{j}</MenuItem>)}
        </Select>
      </FormControl>

      {subData ? (
        <>
          <FormControl fullWidth sx={{ mb: 2 }}>
            <InputLabel>Filter by Main Cost Type</InputLabel>
            <Select
              value={parentChoice}
              label="Filter by Main Cost Type"
              onChange={(e) => setParentChoice(String(e.target.value))}
            >
              {parentOptions.map(o => <MenuItem key={o} value={o}>{o}</MenuItem>)}
            </Select>
          </FormControl>

          <HorizontalDiffBarChart
            rows={viewData}
            yField="category"
            title={`Subcategory Differences (${parentChoice})`}
            height={520}
          />

          <pre style={{ overflow: "auto" }}>{JSON.stringify(viewData, null, 2)}</pre>
        </>
      ) : (
        <Alert severity="info">Select a project to view.</Alert>
      )}
    </Paper>
  );
}

  if (tabIndex === 4) {
    

    return (
      <Paper sx={{ p: 2 }}>
        <Typography variant="h6" mb={2}>Sub-Subcategory-Level Breakdown</Typography>

        <FormControl fullWidth sx={{ mb: 2 }}>
          <InputLabel>Selected Project</InputLabel>
          <Select value={selectedJobChildren} label="Selected Project" onChange={async (e) => {
            const j = String(e.target.value);
            setSelectedJobChildren(j);
            const b = await getBreakdown(j);
            setData(b.children);
            setMainChoice("ALL");
            setSubChoice("ALL");
          }}>
            {jobNos.map(j => <MenuItem key={j} value={j}>{j}</MenuItem>)}
          </Select>
        </FormControl>

        {incomeTax.map((c, idx) => (
          <Alert key={idx} severity="info" sx={{ mb: 2 }}>
            <b>INCOME TAX DATA</b><br />
            {period1Label.toUpperCase()}: {Number(c.file1_metric ?? 0).toFixed(2)} million<br />
            {period2Label.toUpperCase()}: {Number(c.file2_metric ?? 0).toFixed(2)} million<br />
            Difference: {Number(c.difference ?? 0).toFixed(2)} million
          </Alert>
        ))}

        {data ? (
          <>
            <FormControl fullWidth sx={{ mb: 2 }}>
              <InputLabel>Filter by Main Cost Type</InputLabel>
              <Select value={mainChoice} label="Filter by Main Cost Type" onChange={(e) => setMainChoice(String(e.target.value))}>
                {mainOpts.map(o => <MenuItem key={o} value={o}>{o}</MenuItem>)}
              </Select>
            </FormControl>

            <FormControl fullWidth sx={{ mb: 2 }}>
              <InputLabel>Filter by Subcategory</InputLabel>
              <Select value={subChoice} label="Filter by Subcategory" onChange={(e) => setSubChoice(String(e.target.value))}>
                {subOpts.map(o => <MenuItem key={o} value={o}>{o}</MenuItem>)}
              </Select>
            </FormControl>

            <HorizontalDiffBarChart
            rows={view}
            yField="category"
            title={`Children Differences (${mainChoice} → ${subChoice})`}
            height={520}
            />

            <pre style={{ overflow: "auto" }}>{JSON.stringify(view, null, 2)}</pre>
          </>
        ) : <Alert severity="info">Select a project to view.</Alert>}
      </Paper>
    );
  }

  // tabIndex === 5
  return (
    <Paper sx={{ p: 2 }}>
      <Typography variant="h6" mb={2}>Expandable Cost Tree</Typography>

      <FormControl fullWidth sx={{ mb: 2 }}>
        <InputLabel>Selected Project</InputLabel>
        <Select value={selectedJobTree} label="Selected Project" onChange={async (e) => {
          const j = String(e.target.value);
          setSelectedJobTree(j);
          const b = await getBreakdown(j);
          setProjectBreakdownCache(prev => ({ ...prev, [j]: b }));
        }}>
          {jobNos.map(j => <MenuItem key={j} value={j}>{j}</MenuItem>)}
        </Select>
      </FormControl>

      <CostTree
        projectKey={selectedJobTree}
        getBreakdown={getBreakdown}
        period1Label={period1Label}
        period2Label={period2Label}
      />
    </Paper>
  );
}
