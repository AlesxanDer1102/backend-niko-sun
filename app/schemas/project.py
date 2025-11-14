"""
Project schemas for request/response validation
"""
from pydantic import BaseModel, Field, validator
from typing import Optional
from datetime import datetime, date
from decimal import Decimal
from uuid import UUID


class ProjectBase(BaseModel):
    """Base project schema"""
    name: str = Field(..., min_length=3, max_length=255)
    description: Optional[str] = None
    location: str = Field(..., min_length=3, max_length=255)
    location_lat: Optional[Decimal] = Field(None, ge=-90, le=90)
    location_lng: Optional[Decimal] = Field(None, ge=-180, le=180)


class ProjectCreate(ProjectBase):
    """Schema for creating a new project"""
    capacity_kw: Decimal = Field(..., gt=0, decimal_places=2)
    panel_count: int = Field(..., gt=0)
    installation_date: Optional[date] = None

    # Tokenization
    total_tokens: int = Field(..., gt=0, le=100000)
    token_price_usd: Decimal = Field(..., gt=0, decimal_places=2)

    # Financial
    lease_rate: Decimal = Field(..., ge=0, le=100, decimal_places=2)
    electricity_rate_usd: Decimal = Field(..., gt=0, decimal_places=4)

    # Client
    client_name: Optional[str] = Field(None, max_length=255)
    client_type: Optional[str] = Field(None, pattern="^(school|residential|commercial|community)$")

    @validator('lease_rate')
    def validate_lease_rate(cls, v):
        """Validate lease rate is reasonable"""
        if v > 100:
            raise ValueError('Lease rate cannot exceed 100%')
        return v


class ProjectUpdate(BaseModel):
    """Schema for updating project"""
    name: Optional[str] = Field(None, min_length=3, max_length=255)
    description: Optional[str] = None
    status: Optional[str] = Field(None, pattern="^(active|paused|completed|pending)$")
    lease_rate: Optional[Decimal] = Field(None, ge=0, le=100)
    electricity_rate_usd: Optional[Decimal] = Field(None, gt=0)


class ProjectResponse(ProjectBase):
    """Schema for project response"""
    id: UUID
    capacity_kw: Decimal
    panel_count: int
    installation_date: date
    total_tokens: int
    token_price_usd: Decimal
    lease_rate: Decimal
    electricity_rate_usd: Decimal
    client_name: Optional[str]
    client_type: Optional[str]
    status: str

    # Blockchain
    contract_address: Optional[str]
    contract_token_id: Optional[int]
    blockchain_network: str

    # Metrics
    total_energy_kwh: Decimal
    total_income_usd: Decimal
    total_co2_kg: Decimal

    # Timestamps
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ProjectWithMetrics(ProjectResponse):
    """Project with additional calculated metrics"""
    tokens_sold: Optional[int] = 0
    tokens_available: Optional[int] = 0
    total_investors: Optional[int] = 0
    avg_daily_energy_kwh: Optional[Decimal] = None
    projected_annual_roi: Optional[Decimal] = None


class ProjectListResponse(BaseModel):
    """Paginated list of projects"""
    items: list[ProjectResponse]
    total: int
    page: int
    page_size: int
    total_pages: int
