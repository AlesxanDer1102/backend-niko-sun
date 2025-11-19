"""
Transaction endpoints
"""
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import Optional
from uuid import UUID
import math

from app.api.deps import get_db, get_current_user, get_optional_user
from app.schemas.transaction import (
    TransactionResponse,
    TransactionListResponse,
    TransactionConfirmRequest,
    TransactionConfirmResponse
)
from app.services.transaction_service import TransactionService
from app.models.user import User
from app.models.project import Project

router = APIRouter(prefix="/transactions", tags=["Transactions"])


@router.get("/", response_model=TransactionListResponse)
async def list_transactions(
    wallet: Optional[str] = Query(None, description="Filter by wallet address"),
    project_id: Optional[UUID] = Query(None, description="Filter by project ID"),
    type: Optional[str] = Query(None, description="Filter by type (mint, transfer, payout, energy_record)"),
    status: Optional[str] = Query(None, description="Filter by status (pending, confirmed, failed)"),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page"),
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user)
):
    """
    List transactions with optional filters

    - **wallet**: Filter by wallet address (from or to)
    - **project_id**: Filter by project
    - **type**: Filter by transaction type
    - **status**: Filter by transaction status
    - **page**: Page number (default: 1)
    - **page_size**: Items per page (default: 20, max: 100)

    Public endpoint (authentication optional)
    """
    skip = (page - 1) * page_size

    # Get transactions
    transactions, total = await TransactionService.get_transactions(
        db=db,
        wallet_address=wallet,
        project_id=project_id,
        transaction_type=type,
        transaction_status=status,
        skip=skip,
        limit=page_size
    )

    # Enrich with project names
    transaction_responses = []
    for tx in transactions:
        tx_dict = TransactionResponse.model_validate(tx).model_dump()

        # Add project name if project_id exists
        if tx.project_id:
            project_result = await db.execute(
                select(Project).where(Project.id == tx.project_id)
            )
            project = project_result.scalar_one_or_none()
            if project:
                tx_dict['project_name'] = project.name

        transaction_responses.append(TransactionResponse(**tx_dict))

    total_pages = math.ceil(total / page_size) if total > 0 else 0

    return TransactionListResponse(
        items=transaction_responses,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages
    )


@router.get("/{transaction_id}", response_model=TransactionResponse)
async def get_transaction(
    transaction_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    """
    Get transaction details by ID
    """
    transaction = await TransactionService.get_transaction_by_id(db, transaction_id)

    if not transaction:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Transaction not found"
        )

    tx_dict = TransactionResponse.model_validate(transaction).model_dump()

    # Add project name if exists
    if transaction.project_id:
        project_result = await db.execute(
            select(Project).where(Project.id == transaction.project_id)
        )
        project = project_result.scalar_one_or_none()
        if project:
            tx_dict['project_name'] = project.name

    return TransactionResponse(**tx_dict)


@router.post("/confirm", response_model=TransactionConfirmResponse)
async def confirm_transaction(
    confirm_data: TransactionConfirmRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Confirm a blockchain transaction

    **Requires authentication**

    Updates a pending transaction with blockchain data (tx_hash, block_number, etc.)
    after the transaction has been executed on the blockchain.

    - **transaction_id**: UUID of the transaction in the database
    - **tx_hash**: Blockchain transaction hash (0x...)
    - **block_number**: Block number where transaction was included
    - **gas_used**: Gas consumed by the transaction
    - **status**: Transaction status (confirmed or failed)
    """
    transaction = await TransactionService.confirm_transaction(db, confirm_data)

    tx_dict = TransactionResponse.model_validate(transaction).model_dump()

    # Add project name if exists
    if transaction.project_id:
        project_result = await db.execute(
            select(Project).where(Project.id == transaction.project_id)
        )
        project = project_result.scalar_one_or_none()
        if project:
            tx_dict['project_name'] = project.name

    return TransactionConfirmResponse(
        success=True,
        transaction=TransactionResponse(**tx_dict),
        message="Transaction confirmed successfully"
    )


@router.get("/stats/summary")
async def get_transaction_stats(
    wallet: Optional[str] = Query(None, description="Filter by wallet address"),
    project_id: Optional[UUID] = Query(None, description="Filter by project ID"),
    db: AsyncSession = Depends(get_db)
):
    """
    Get transaction statistics

    Returns counts by type, status, and total volume

    - **wallet**: Optional wallet address filter
    - **project_id**: Optional project ID filter
    """
    stats = await TransactionService.get_transaction_stats(
        db=db,
        wallet_address=wallet,
        project_id=project_id
    )

    return stats
