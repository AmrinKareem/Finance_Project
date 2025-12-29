from pydantic import BaseModel


class FiltersResponse(BaseModel):
    periods: list[str]
    projects: list[int]


class RunAnalysisRequest(BaseModel):
    from_period: str
    to_period: str
    project_no: int
    metric: str  # "forecast_costs_at_completion" | "ytd_actual"


class ChatRequest(BaseModel):
    user_input: str
    system_prompt: str
