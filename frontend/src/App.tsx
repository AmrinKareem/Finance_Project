import React, { useEffect, useMemo, useState } from "react";
import { Box, Typography, Paper, Tabs, Tab, Alert } from "@mui/material";
import { periodToLabel } from "./utils/period";
import type { Metric } from "./types";
import { fetchFilters, runAnalysis } from "./api";
import Sidebar from "./components/Sidebar";
import TabsView from "./components/TabsView";

export default function App() {
  const [filtersLoading, setFiltersLoading] = useState(true);
  const [periods, setPeriods] = useState<string[]>([]);
  const [projects, setProjects] = useState<number[]>([]);
  const [fromPeriod, setFromPeriod] = useState<string>("");
  const [toPeriod, setToPeriod] = useState<string>("");
  const [projectNo, setProjectNo] = useState<number | null>(null);
  const [metric, setMetric] = useState<Metric>("forecast_costs_at_completion");

  const [analysisDone, setAnalysisDone] = useState(false);
  const [runResp, setRunResp] = useState<any>(null);
  const [error, setError] = useState<string>("");

  const [tabIndex, setTabIndex] = useState(0);
  const canRun = useMemo(() => {
    if (!fromPeriod || !toPeriod || projectNo == null) return false;
    return parseInt(toPeriod) >= parseInt(fromPeriod);
  }, [fromPeriod, toPeriod, projectNo]);
  useEffect(() => {
    (async () => {
      try {
        setFiltersLoading(true);
        const f = await fetchFilters();
        setPeriods(f.periods);
        setProjects(f.projects);

        setFromPeriod(f.periods.includes("201901") ? "201901" : f.periods[0]);
        setToPeriod(f.periods.includes("202001") ? "202001" : f.periods[Math.min(1, f.periods.length - 1)]);
        setProjectNo(f.projects.includes(2208) ? 2208 : f.projects[0]);
      } catch (e: any) {
        setError(e?.message ?? String(e));
      } finally {
        setFiltersLoading(false);
      }
    })();
  }, []);

  useEffect(() => {
  setAnalysisDone(false);
  setRunResp(null);
  }, [fromPeriod, toPeriod, projectNo, metric]);


  async function onRun() {
    setError("");
    if (!canRun || projectNo == null) return;

    try {
      const resp = await runAnalysis({
        from_period: fromPeriod,
        to_period: toPeriod,
        project_no: projectNo,
        metric
      });
      setRunResp(resp);
      setAnalysisDone(true);
    } catch (e: any) {
      setRunResp(null);
      setAnalysisDone(false);
      setError(e?.response?.data?.detail ?? e?.message ?? String(e));
    }
  }

  return (
    <Box display="flex" height="100vh">
      <Sidebar
        loading={filtersLoading}
        periods={periods}
        projects={projects}
        fromPeriod={fromPeriod}
        toPeriod={toPeriod}
        projectNo={projectNo}
        metric={metric}
        onChangeFromPeriod={setFromPeriod}
        onChangeToPeriod={setToPeriod}
        onChangeProjectNo={setProjectNo}
        onChangeMetric={setMetric}
        onRun={onRun}
        canRun={canRun}
      />

      <Box flex={1} p={2} sx={{ overflow: "auto" }}>
        <Paper sx={{ p: 2, mb: 2, background: "#0f172a", border: "1px solid #1e293b" }}>
          <Typography variant="h4" sx={{ color: "#4DB8FF", fontWeight: 800 }}>
            Finance: Cost Monitoring Dashboard
          </Typography>
        </Paper>

        <Typography sx={{ mb: 2 }}>
          This dashboard visualizes the differences in project costs (EAC or YTD), highlighting project-level changes,
          major cost-type contributions, sub cost lines changes under each main cost type and further down to the lowest
          level of cost line under each sub cost line. Values are in millions.
        </Typography>

        {error ? <Alert severity="error" sx={{ mb: 2 }}>{error}</Alert> : null}

        {!analysisDone || !runResp ? (
          <Alert severity="info">Enter the to and from period and run analysis to get results.</Alert>
        ) : (
          <>
            <Tabs value={tabIndex} onChange={(_, v) => setTabIndex(v)} sx={{ mb: 2 }}>
              <Tab label="Overall Summary" />
              <Tab label="Project Summary" />
              <Tab label="Main Cost Driver" />
              <Tab label="Sub Categories" />
              <Tab label="Sub-Subcategories" />
              <Tab label="Cost Trajectory Explorer" />
            </Tabs>

            <TabsView
              tabIndex={tabIndex}
              fromPeriod={fromPeriod}
              toPeriod={toPeriod}
              projectNo={projectNo!}
              metric={metric}
              runResp={runResp}
            />
          </>
        )}
      </Box>
    </Box>
  );
}
