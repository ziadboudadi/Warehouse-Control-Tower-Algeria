"""Request bodies (Pydantic v2). Limits here protect the server from huge or nonsensical parameters."""
from typing import Literal, Optional

from pydantic import BaseModel, Field, model_validator

Strategy = Literal["fcfs", "cutoff_daily", "zone"]


class WaveSimRequest(BaseModel):
    n_min: int = Field(1, ge=1, le=200)
    n_max: int = Field(17, ge=1, le=200)

    @model_validator(mode="after")
    def check_range(self):
        if self.n_max < self.n_min or self.n_max - self.n_min > 49:
            raise ValueError("n_max must be >= n_min and at most 49 above it")
        return self


class PlanRequest(BaseModel):
    strategies: list[Strategy] = Field(default_factory=lambda: ["fcfs", "cutoff_daily", "zone"], min_length=1, max_length=3)
    wave_orders: int = Field(10, ge=1, le=200)
    max_lines: Optional[int] = Field(None, ge=1, le=500)
    max_units: Optional[int] = Field(None, ge=1, le=100_000)
    include_assignments: bool = False


class ExportRequest(PlanRequest):
    strategy: Strategy = "fcfs"

    @model_validator(mode="after")
    def strategy_must_be_compared(self):
        if self.strategy not in self.strategies:
            raise ValueError("strategy must be one of the compared strategies")
        return self


class SlottingRequest(BaseModel):
    wave_orders: int = Field(10, ge=1, le=200)


class LabourRequest(BaseModel):
    wave_orders: int = Field(10, ge=1, le=200)
    speed: float = Field(0.8, gt=0, le=5)
    wage: float = Field(175, ge=0)
    sec_per_line: float = Field(30, ge=0)
    sec_per_wave: float = Field(120, ge=0)
    shift_hours: float = Field(8, gt=0, le=24)
    utilisation: float = Field(0.75, gt=0, le=1)
    target_lines_per_day: Optional[float] = Field(None, gt=0)
