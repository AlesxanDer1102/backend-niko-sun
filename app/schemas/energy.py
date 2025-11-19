"""
Energy record schemas for request/response validation
"""
from pydantic import BaseModel, Field, validator
from typing import Optional
from datetime import datetime, date
from decimal import Decimal
from uuid import UUID


class EnergyRecordCreate(BaseModel):
    """Schema for creating a new energy record"""
    date: date
    energy_kwh: Decimal = Field(..., gt=0, decimal_places=2)
    solar_irradiance: Optional[Decimal] = Field(None, ge=0, decimal_places=2)
    temperature_avg: Optional[Decimal] = Field(None, decimal_places=1)
    source: str = Field(default="manual", pattern="^(simulated|api|manual|iot_sensor)$")

    @validator('date')
    def validate_date(cls, v):
        """Validate date is not in the future"""
        if v > date.today():
            raise ValueError('Date cannot be in the future')
        return v


class EnergyRecordResponse(BaseModel):
    """Schema for energy record response"""
    id: UUID
    project_id: UUID
    date: date
    energy_kwh: Decimal
    solar_irradiance: Optional[Decimal]
    temperature_avg: Optional[Decimal]
    source: str
    created_at: datetime

    class Config:
        from_attributes = True


class EnergyRecordWithDistribution(EnergyRecordResponse):
    """Energy record with distribution info"""
    distributions: Optional[dict] = None


class EnergyHistoryResponse(BaseModel):
    """Response for energy history"""
    project_id: UUID
    project_name: str
    total_records: int
    records: list[EnergyRecordResponse]
    summary: dict


class EnergySummary(BaseModel):
    """Summary statistics for energy records"""
    total_energy_kwh: Decimal
    avg_daily_energy_kwh: Decimal
    max_daily_energy_kwh: Decimal
    min_daily_energy_kwh: Decimal
    total_days: int
