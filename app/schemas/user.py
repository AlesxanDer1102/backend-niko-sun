"""
User schemas for request/response validation
"""
from pydantic import BaseModel, EmailStr, Field, validator
from typing import Optional
from datetime import datetime
from uuid import UUID


class UserBase(BaseModel):
    """Base user schema"""
    email: EmailStr
    full_name: str = Field(..., min_length=2, max_length=255)


class UserCreate(UserBase):
    """Schema for creating a new user"""
    password: str = Field(..., min_length=8, max_length=100)
    wallet_address: Optional[str] = Field(None, min_length=42, max_length=42)

    @validator('password')
    def validate_password(cls, v):
        """Validate password strength"""
        if not any(char.isupper() for char in v):
            raise ValueError('Password must contain at least one uppercase letter')
        if not any(char.isdigit() for char in v):
            raise ValueError('Password must contain at least one digit')
        return v

    @validator('wallet_address')
    def validate_wallet_address(cls, v):
        """Validate Ethereum address format"""
        if v and not v.startswith('0x'):
            raise ValueError('Wallet address must start with 0x')
        return v.lower() if v else v


class UserLogin(BaseModel):
    """Schema for user login"""
    email: EmailStr
    password: str


class UserUpdate(BaseModel):
    """Schema for updating user"""
    full_name: Optional[str] = Field(None, min_length=2, max_length=255)
    wallet_address: Optional[str] = Field(None, min_length=42, max_length=42)

    @validator('wallet_address')
    def validate_wallet_address(cls, v):
        if v and not v.startswith('0x'):
            raise ValueError('Wallet address must start with 0x')
        return v.lower() if v else v


class UserResponse(UserBase):
    """Schema for user response"""
    id: UUID
    wallet_address: Optional[str]
    role: str
    is_active: bool
    created_at: datetime
    last_login: Optional[datetime]

    class Config:
        from_attributes = True


class Token(BaseModel):
    """Schema for authentication token"""
    access_token: str
    refresh_token: Optional[str] = None
    token_type: str = "bearer"
    user: UserResponse


class TokenRefresh(BaseModel):
    """Schema for refreshing token"""
    refresh_token: str
