"""
Token schemas for token purchase and ownership
"""
from pydantic import BaseModel, Field, validator
from typing import Optional
from datetime import datetime
from decimal import Decimal
from uuid import UUID


class TokenPurchaseRequest(BaseModel):
    """Schema for purchasing tokens"""
    project_id: UUID
    quantity: int = Field(..., gt=0, le=1000)

    @validator('quantity')
    def validate_quantity(cls, v):
        """Validate reasonable quantity"""
        if v <= 0:
            raise ValueError('Quantity must be positive')
        if v > 1000:
            raise ValueError('Maximum 1000 tokens per purchase')
        return v


class TokenPurchaseResponse(BaseModel):
    """Response after purchasing tokens"""
    transaction_id: UUID
    project_id: UUID
    project_name: str
    quantity: int
    total_amount_usd: Decimal
    tx_hash: Optional[str]
    status: str
    message: str = "Purchase successful"


class TokenOwnershipResponse(BaseModel):
    """Schema for token ownership details"""
    id: UUID
    project_id: UUID
    owner_wallet: str
    quantity: int
    total_energy_kwh: Decimal
    total_income_usd: Decimal
    total_co2_kg: Decimal
    last_blockchain_sync: Optional[datetime]
    created_at: datetime

    class Config:
        from_attributes = True


class PortfolioItem(BaseModel):
    """Portfolio item with project details"""
    ownership_id: UUID
    project_id: UUID
    project_name: str
    project_location: str
    project_capacity_kw: Decimal
    quantity: int
    investment_usd: Decimal
    total_energy_kwh: Decimal
    total_income_usd: Decimal
    total_co2_kg: Decimal
    roi_percentage: Optional[Decimal]
    created_at: datetime


class PortfolioResponse(BaseModel):
    """User's complete portfolio"""
    wallet_address: str
    total_projects: int
    total_tokens: int
    total_investment_usd: Decimal
    total_income_usd: Decimal
    total_energy_kwh: Decimal
    total_co2_kg: Decimal
    overall_roi_percentage: Decimal
    items: list[PortfolioItem]


class TokenBalanceRequest(BaseModel):
    """Request to check token balance"""
    wallet_address: str = Field(..., min_length=42, max_length=42)
    project_id: Optional[UUID] = None

    @validator('wallet_address')
    def validate_wallet(cls, v):
        if not v.startswith('0x'):
            raise ValueError('Invalid wallet address format')
        return v.lower()


class TokenBalanceResponse(BaseModel):
    """Token balance response"""
    wallet_address: str
    project_id: Optional[UUID]
    balance: int
    last_synced: datetime
