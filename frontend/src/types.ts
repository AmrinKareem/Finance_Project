export type Metric = "forecast_costs_at_completion" | "ytd_actual";

export type FiltersResponse = {
  periods: string[];
  projects: number[];
};

export type RunResponse = {
  result: any;
  projects_df: Array<any>;
  period1_label: string;
  period2_label: string;
  summary_markdown?: string;
};
