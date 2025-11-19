"""
Transaction service - Business logic for transaction management
"""
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, or_, desc
from fastapi import HTTPException, status
from typing import Optional, List, Tuple
from uuid import UUID
from datetime import datetime
from decimal import Decimal

from app.models.transaction import Transaction, TransactionType, TransactionStatus
from app.models.project import Project
from app.models.user import User
from app.schemas.transaction import TransactionConfirmRequest


class TransactionService:
    """Transaction management service"""

    @staticmethod
    async def get_transactions(
        db: AsyncSession,
        wallet_address: Optional[str] = None,
        user_id: Optional[UUID] = None,
        project_id: Optional[UUID] = None,
        transaction_type: Optional[str] = None,
        transaction_status: Optional[str] = None,
        skip: int = 0,
        limit: int = 20
    ) -> Tuple[List[Transaction], int]:
        """
        Get paginated list of transactions with filters

        Args:
            db: Database session
            wallet_address: Filter by wallet address
            user_id: Filter by user ID
            project_id: Filter by project ID
            transaction_type: Filter by transaction type
            transaction_status: Filter by status
            skip: Number of records to skip
            limit: Maximum number of records to return

        Returns:
            Tuple of (list of transactions, total count)
        """
        # Build base query
        query = select(Transaction)
        count_query = select(func.count(Transaction.id))

        # Apply filters
        filters = []

        if wallet_address:
            wallet_lower = wallet_address.lower()
            filters.append(
                or_(
                    Transaction.from_wallet == wallet_lower,
                    Transaction.to_wallet == wallet_lower
                )
            )

        if user_id:
            filters.append(Transaction.user_id == user_id)

        if project_id:
            filters.append(Transaction.project_id == project_id)

        if transaction_type:
            filters.append(Transaction.type == transaction_type)

        if transaction_status:
            filters.append(Transaction.status == transaction_status)

        if filters:
            query = query.where(and_(*filters))
            count_query = count_query.where(and_(*filters))

        # Get total count
        total_result = await db.execute(count_query)
        total = total_result.scalar_one()

        # Apply pagination and ordering
        query = query.order_by(desc(Transaction.created_at)).offset(skip).limit(limit)

        # Execute query
        result = await db.execute(query)
        transactions = result.scalars().all()

        return list(transactions), total

    @staticmethod
    async def get_transaction_by_id(
        db: AsyncSession,
        transaction_id: UUID
    ) -> Optional[Transaction]:
        """
        Get transaction by ID

        Args:
            db: Database session
            transaction_id: Transaction UUID

        Returns:
            Transaction or None if not found
        """
        result = await db.execute(
            select(Transaction).where(Transaction.id == transaction_id)
        )
        return result.scalar_one_or_none()

    @staticmethod
    async def confirm_transaction(
        db: AsyncSession,
        confirm_data: TransactionConfirmRequest
    ) -> Transaction:
        """
        Confirm a blockchain transaction by adding tx_hash and blockchain data

        Args:
            db: Database session
            confirm_data: Transaction confirmation data

        Returns:
            Updated transaction

        Raises:
            HTTPException: If transaction not found or already confirmed
        """
        # Get transaction
        transaction = await TransactionService.get_transaction_by_id(
            db, confirm_data.transaction_id
        )

        if not transaction:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Transaction not found"
            )

        # Check if already confirmed
        if transaction.tx_hash:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Transaction already confirmed"
            )

        # Check if tx_hash already exists
        existing_tx = await db.execute(
            select(Transaction).where(Transaction.tx_hash == confirm_data.tx_hash)
        )
        if existing_tx.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Transaction hash already exists"
            )

        # Update transaction
        transaction.tx_hash = confirm_data.tx_hash
        transaction.block_number = confirm_data.block_number
        transaction.gas_used = confirm_data.gas_used
        transaction.status = confirm_data.status

        await db.commit()
        await db.refresh(transaction)

        return transaction

    @staticmethod
    async def get_transaction_stats(
        db: AsyncSession,
        wallet_address: Optional[str] = None,
        project_id: Optional[UUID] = None
    ) -> dict:
        """
        Get transaction statistics

        Args:
            db: Database session
            wallet_address: Filter by wallet address
            project_id: Filter by project ID

        Returns:
            Dictionary with statistics
        """
        # Build base query
        filters = []

        if wallet_address:
            wallet_lower = wallet_address.lower()
            filters.append(
                or_(
                    Transaction.from_wallet == wallet_lower,
                    Transaction.to_wallet == wallet_lower
                )
            )

        if project_id:
            filters.append(Transaction.project_id == project_id)

        # Total transactions
        count_query = select(func.count(Transaction.id))
        if filters:
            count_query = count_query.where(and_(*filters))

        total_result = await db.execute(count_query)
        total_transactions = total_result.scalar_one()

        # Count by type
        type_counts = {}
        for tx_type in TransactionType:
            type_query = select(func.count(Transaction.id)).where(
                Transaction.type == tx_type.value
            )
            if filters:
                type_query = type_query.where(and_(*filters))

            result = await db.execute(type_query)
            type_counts[tx_type.value] = result.scalar_one()

        # Count by status
        status_counts = {}
        for tx_status in TransactionStatus:
            status_query = select(func.count(Transaction.id)).where(
                Transaction.status == tx_status.value
            )
            if filters:
                status_query = status_query.where(and_(*filters))

            result = await db.execute(status_query)
            status_counts[tx_status.value] = result.scalar_one()

        # Total volume (sum of amount_usd where not null)
        volume_query = select(func.sum(Transaction.amount_usd)).where(
            Transaction.amount_usd.is_not(None)
        )
        if filters:
            volume_query = volume_query.where(and_(*filters))

        volume_result = await db.execute(volume_query)
        total_volume = volume_result.scalar_one() or Decimal("0")

        return {
            "total_transactions": total_transactions,
            "by_type": type_counts,
            "by_status": status_counts,
            "total_volume_usd": float(total_volume)
        }

    @staticmethod
    async def get_recent_transactions(
        db: AsyncSession,
        limit: int = 10
    ) -> List[Transaction]:
        """
        Get most recent transactions

        Args:
            db: Database session
            limit: Maximum number of records to return

        Returns:
            List of recent transactions
        """
        result = await db.execute(
            select(Transaction)
            .order_by(desc(Transaction.created_at))
            .limit(limit)
        )
        return result.scalars().all()
