"""
Transaction schemas
"""
from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime
from decimal import Decimal
from uuid import UUID


class TransactionBase(BaseModel):
    """Base transaction schema"""
    type: str
    amount_usd: Optional[Decimal] = None
    quantity: Optional[int] = None
    energy_kwh: Optional[Decimal] = None


class TransactionCreate(TransactionBase):
    """Schema for creating transaction"""
    user_id: Optional[UUID] = None
    project_id: Optional[UUID] = None
    tx_hash: Optional[str] = None
    from_wallet: Optional[str] = None
    to_wallet: Optional[str] = None
    status: str = "pending"
    metadata: Optional[dict] = None


class TransactionResponse(TransactionBase):
    """Schema for transaction response"""
    id: UUID
    user_id: Optional[UUID]
    project_id: Optional[UUID]
    tx_hash: Optional[str]
    from_wallet: Optional[str]
    to_wallet: Optional[str]
    block_number: Optional[int]
    gas_used: Optional[int]
    status: str
    metadata: Optional[dict]
    created_at: datetime

    class Config:
        from_attributes = True


class TransactionListResponse(BaseModel):
    """Paginated list of transactions"""
    items: list[TransactionResponse]
    total: int
    page: int
    page_size: int


class TransactionFilter(BaseModel):
    """Filter for querying transactions"""
    user_id: Optional[UUID] = None
    project_id: Optional[UUID] = None
    wallet_address: Optional[str] = None
    type: Optional[str] = None
    status: Optional[str] = None
    date_from: Optional[datetime] = None
    date_to: Optional[datetime] = None
