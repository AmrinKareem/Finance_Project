import React from "react";
import { Box, Button, CircularProgress, FormControl, InputLabel, MenuItem, Select, Typography, Alert } from "@mui/material";
import type { Metric } from "../types";
import { periodToLabel } from "../utils/period";


export default function Sidebar(props: {
  loading: boolean;
  periods: string[];
  projects: number[];
  fromPeriod: string;
  toPeriod: string;
  projectNo: number | null;
  metric: Metric;
  onChangeFromPeriod: (v: string) => void;
  onChangeToPeriod: (v: string) => void;
  onChangeProjectNo: (v: number) => void;
  onChangeMetric: (v: Metric) => void;
  onRun: () => void;
  canRun: boolean;
}) {
  const {
    loading, periods, projects,
    fromPeriod, toPeriod, projectNo, metric,
    onChangeFromPeriod, onChangeToPeriod, onChangeProjectNo, onChangeMetric,
    onRun, canRun
  } = props;

  return (
    <Box width={320} p={2} sx={{ borderRight: "1px solid #e5e7eb" }}>
      <Typography variant="h6" mb={2}>Choose Project Details</Typography>

      {loading ? <CircularProgress /> : null}

      {!loading && !canRun ? (
        <Alert severity="warning" sx={{ mb: 2 }}>
          To period must be the same as or after From period.
        </Alert>
      ) : null}

      <FormControl fullWidth sx={{ mb: 2 }}>
        <InputLabel>From period</InputLabel>
        <Select value={fromPeriod} label="From period" onChange={(e) => onChangeFromPeriod(String(e.target.value))}>
          {periods.map(p => <MenuItem value={p}>{periodToLabel(p)}</MenuItem>)}
        </Select>
      </FormControl>

      <FormControl fullWidth sx={{ mb: 2 }}>
        <InputLabel>To period</InputLabel>
        <Select value={toPeriod} label="To period" onChange={(e) => onChangeToPeriod(String(e.target.value))}>
          {periods.map(p => <MenuItem value={p}>{periodToLabel(p)}</MenuItem>)}
        </Select>
      </FormControl>

      <FormControl fullWidth sx={{ mb: 2 }}>
        <InputLabel>Project number</InputLabel>
        <Select
          value={projectNo ?? ""}
          label="Project number"
          onChange={(e) => onChangeProjectNo(Number(e.target.value))}
        >
          {projects.map(p => <MenuItem key={p} value={p}>{p}</MenuItem>)}
        </Select>
      </FormControl>

      <FormControl fullWidth sx={{ mb: 2 }}>
        <InputLabel>Metric</InputLabel>
        <Select value={metric} label="Metric" onChange={(e) => onChangeMetric(e.target.value as Metric)}>
          <MenuItem value="forecast_costs_at_completion">forecast_costs_at_completion</MenuItem>
          <MenuItem value="ytd_actual">ytd_actual</MenuItem>
        </Select>
      </FormControl>

      <Button variant="contained" fullWidth onClick={onRun} disabled={loading || !canRun}>
        Run analysis
      </Button>
    </Box>
  );
}
