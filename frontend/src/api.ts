import axios from "axios";
import type { FiltersResponse, Metric, RunResponse } from "./types";

const API_BASE = "http://localhost:8000/api";

export async function fetchFilters(): Promise<FiltersResponse> {
  const { data } = await axios.get(`${API_BASE}/filters`);
  return data;
}

export async function runAnalysis(params: {
  from_period: string;
  to_period: string;
  project_no: number;
  metric: Metric;
}): Promise<RunResponse> {
  const { data } = await axios.post(`${API_BASE}/run`, params);
  return data;
}

export async function fetchOverallSummary(params: {
  from_period: string;
  to_period: string;
  metric: Metric;
}): Promise<any> {
  const { data } = await axios.get(`${API_BASE}/overall_summary`, { params });
  return data;
}

export async function fetchProjectBreakdown(params: {
  from_period: string;
  to_period: string;
  project_no: number;
  metric: Metric;
}): Promise<any> {
  const { data } = await axios.get(`${API_BASE}/project_breakdown`, { params });
  return data;
}

export async function chat(params: { user_input: string; system_prompt: string }): Promise<string> {
  const { data } = await axios.post(`${API_BASE}/chat`, params);
  return data.answer;
}

export async function downloadDocx(parts: string): Promise<Blob> {
  const { data } = await axios.get(`${API_BASE}/download/docx`, {
    params: { parts },
    responseType: "blob"
  });
  return data;
}

export async function downloadXlsx(payload: any): Promise<Blob> {
  const { data } = await axios.post(`${API_BASE}/download/xlsx`, payload, {
    responseType: "blob"
  });
  return data;
}
