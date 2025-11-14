"""
Token endpoints - Token purchase and portfolio
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional
from uuid import UUID

from app.api.deps import get_db, get_current_user, get_optional_user
from app.schemas.token import (
    TokenPurchaseRequest,
    TokenPurchaseResponse,
    PortfolioResponse,
    TokenBalanceRequest,
    TokenBalanceResponse
)
from app.services.token_service import TokenService
from app.models.user import User

router = APIRouter(prefix="/tokens", tags=["Tokens"])


@router.post("/purchase", response_model=TokenPurchaseResponse)
async def purchase_tokens(
    purchase_data: TokenPurchaseRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Purchase tokens from a project

    **Requires authentication and wallet address**

    This endpoint records the purchase in the database.
    For MVP, blockchain minting happens via admin endpoints.
    In production, this would trigger smart contract interaction.

    Steps:
    1. Validates project and token availability
    2. Records ownership in database
    3. Creates transaction record
    4. Returns purchase details
    """
    if not current_user.wallet_address:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Wallet address required. Please update your profile."
        )

    result = await TokenService.purchase_tokens(
        db=db,
        project_id=purchase_data.project_id,
        user_wallet=current_user.wallet_address,
        quantity=purchase_data.quantity,
        user_id=current_user.id
    )

    return TokenPurchaseResponse(
        transaction_id=result["transaction"].id,
        project_id=result["project"].id,
        project_name=result["project"].name,
        quantity=purchase_data.quantity,
        total_amount_usd=result["total_cost"],
        tx_hash=result["transaction"].tx_hash,
        status=result["transaction"].status.value,
        message="Purchase successful. Tokens will be minted to your wallet."
    )


@router.get("/portfolio", response_model=PortfolioResponse)
async def get_my_portfolio(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Get current user's token portfolio

    Returns:
    - All projects invested in
    - Total tokens owned
    - Total investment and returns
    - Energy generated and CO2 avoided
    - ROI percentage
    """
    if not current_user.wallet_address:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No wallet address associated with account"
        )

    portfolio = await TokenService.get_user_portfolio(
        db=db,
        wallet_address=current_user.wallet_address,
        user_id=current_user.id
    )

    return PortfolioResponse(**portfolio)


@router.get("/portfolio/{wallet_address}", response_model=PortfolioResponse)
async def get_portfolio_by_wallet(
    wallet_address: str,
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user)
):
    """
    Get portfolio for any wallet address

    Public endpoint - can be used to view any wallet's portfolio
    """
    portfolio = await TokenService.get_user_portfolio(
        db=db,
        wallet_address=wallet_address
    )

    return PortfolioResponse(**portfolio)


@router.post("/balance", response_model=TokenBalanceResponse)
async def get_token_balance(
    balance_request: TokenBalanceRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Get token balance for a specific wallet and project

    Public endpoint
    """
    if balance_request.project_id:
        balance = await TokenService.get_token_balance(
            db=db,
            wallet_address=balance_request.wallet_address,
            project_id=balance_request.project_id
        )

        return TokenBalanceResponse(
            wallet_address=balance_request.wallet_address,
            project_id=balance_request.project_id,
            balance=balance,
            last_synced=None  # TODO: Add sync timestamp
        )
    else:
        # Get total balance across all projects
        portfolio = await TokenService.get_user_portfolio(
            db=db,
            wallet_address=balance_request.wallet_address
        )

        return TokenBalanceResponse(
            wallet_address=balance_request.wallet_address,
            project_id=None,
            balance=portfolio["total_tokens"],
            last_synced=None
        )
