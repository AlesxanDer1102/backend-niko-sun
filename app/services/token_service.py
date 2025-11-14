"""
Token service - Business logic for token operations
"""
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_
from fastapi import HTTPException, status
from typing import List, Optional
from uuid import UUID
from datetime import datetime
from decimal import Decimal
import logging

from app.models.project import Project
from app.models.token_ownership import TokenOwnership
from app.models.transaction import Transaction, TransactionType, TransactionStatus
from app.models.user import User
from app.schemas.token import PortfolioItem

logger = logging.getLogger(__name__)


class TokenService:
    """Token purchase and management service"""

    @staticmethod
    async def purchase_tokens(
        db: AsyncSession,
        project_id: UUID,
        user_wallet: str,
        quantity: int,
        user_id: Optional[UUID] = None,
        blockchain_tx_hash: Optional[str] = None
    ) -> dict:
        """
        Purchase tokens (record ownership)
        Note: In MVP, blockchain minting happens separately via admin/blockchain endpoints

        Args:
            db: Database session
            project_id: Project ID
            user_wallet: Buyer's wallet address
            quantity: Number of tokens to purchase
            user_id: Optional user ID if registered
            blockchain_tx_hash: Optional blockchain transaction hash

        Returns:
            Dictionary with ownership and transaction info

        Raises:
            HTTPException: If project not found or insufficient tokens
        """
        # Get project
        result = await db.execute(
            select(Project).where(Project.id == project_id)
        )
        project = result.scalar_one_or_none()

        if not project:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Project not found"
            )

        if project.status != "active":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Project is not active"
            )

        # Check available tokens
        tokens_sold_query = select(func.sum(TokenOwnership.quantity)).where(
            TokenOwnership.project_id == project_id
        )
        result = await db.execute(tokens_sold_query)
        tokens_sold = result.scalar() or 0

        tokens_available = project.total_tokens - tokens_sold

        if quantity > tokens_available:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Only {tokens_available} tokens available"
            )

        # Calculate cost
        total_cost = project.token_price_usd * quantity

        # Get or create ownership record
        wallet_lower = user_wallet.lower()
        ownership_query = select(TokenOwnership).where(
            and_(
                TokenOwnership.project_id == project_id,
                TokenOwnership.owner_wallet == wallet_lower
            )
        )
        result = await db.execute(ownership_query)
        ownership = result.scalar_one_or_none()

        if ownership:
            ownership.quantity += quantity
            ownership.updated_at = datetime.utcnow()
        else:
            ownership = TokenOwnership(
                project_id=project_id,
                owner_wallet=wallet_lower,
                user_id=user_id,
                quantity=quantity
            )
            db.add(ownership)

        # Create transaction record
        transaction = Transaction(
            user_id=user_id,
            project_id=project_id,
            type=TransactionType.MINT,
            amount_usd=total_cost,
            quantity=quantity,
            tx_hash=blockchain_tx_hash,
            to_wallet=wallet_lower,
            status=TransactionStatus.CONFIRMED if blockchain_tx_hash else TransactionStatus.PENDING,
            metadata={
                "token_price_usd": float(project.token_price_usd),
                "project_name": project.name
            }
        )
        db.add(transaction)

        await db.commit()
        await db.refresh(ownership)
        await db.refresh(transaction)

        logger.info(
            f"Purchase recorded: {quantity} tokens of project {project_id} "
            f"for wallet {wallet_lower}"
        )

        return {
            "ownership": ownership,
            "transaction": transaction,
            "project": project,
            "total_cost": total_cost
        }

    @staticmethod
    async def get_user_portfolio(
        db: AsyncSession,
        wallet_address: str,
        user_id: Optional[UUID] = None
    ) -> dict:
        """
        Get user's complete portfolio

        Args:
            db: Database session
            wallet_address: Wallet address
            user_id: Optional user ID for additional filtering

        Returns:
            Dictionary with portfolio data and metrics
        """
        wallet_lower = wallet_address.lower()

        # Build query
        query = select(TokenOwnership).where(
            TokenOwnership.owner_wallet == wallet_lower
        )

        if user_id:
            query = query.where(TokenOwnership.user_id == user_id)

        # Get ownerships
        result = await db.execute(query)
        ownerships = result.scalars().all()

        if not ownerships:
            return {
                "wallet_address": wallet_lower,
                "total_projects": 0,
                "total_tokens": 0,
                "total_investment_usd": Decimal(0),
                "total_income_usd": Decimal(0),
                "total_energy_kwh": Decimal(0),
                "total_co2_kg": Decimal(0),
                "overall_roi_percentage": Decimal(0),
                "items": []
            }

        # Fetch projects
        project_ids = [o.project_id for o in ownerships]
        projects_result = await db.execute(
            select(Project).where(Project.id.in_(project_ids))
        )
        projects = {p.id: p for p in projects_result.scalars().all()}

        # Build portfolio items
        portfolio_items = []
        total_investment = Decimal(0)
        total_income = Decimal(0)
        total_energy = Decimal(0)
        total_co2 = Decimal(0)
        total_tokens = 0

        for ownership in ownerships:
            project = projects.get(ownership.project_id)
            if not project:
                continue

            investment = project.token_price_usd * ownership.quantity
            total_investment += investment
            total_income += ownership.total_income_usd
            total_energy += ownership.total_energy_kwh
            total_co2 += ownership.total_co2_kg
            total_tokens += ownership.quantity

            # Calculate ROI
            roi = ((ownership.total_income_usd / investment) * 100) if investment > 0 else Decimal(0)

            portfolio_items.append(
                PortfolioItem(
                    ownership_id=ownership.id,
                    project_id=project.id,
                    project_name=project.name,
                    project_location=project.location,
                    project_capacity_kw=project.capacity_kw,
                    quantity=ownership.quantity,
                    investment_usd=investment,
                    total_energy_kwh=ownership.total_energy_kwh,
                    total_income_usd=ownership.total_income_usd,
                    total_co2_kg=ownership.total_co2_kg,
                    roi_percentage=roi,
                    created_at=ownership.created_at
                )
            )

        # Calculate overall ROI
        overall_roi = ((total_income / total_investment) * 100) if total_investment > 0 else Decimal(0)

        return {
            "wallet_address": wallet_lower,
            "total_projects": len(portfolio_items),
            "total_tokens": total_tokens,
            "total_investment_usd": total_investment,
            "total_income_usd": total_income,
            "total_energy_kwh": total_energy,
            "total_co2_kg": total_co2,
            "overall_roi_percentage": overall_roi,
            "items": portfolio_items
        }

    @staticmethod
    async def update_token_returns(
        db: AsyncSession,
        project_id: UUID,
        energy_kwh: Decimal,
        co2_kg: Decimal
    ) -> None:
        """
        Update returns for all token holders of a project
        Called after daily energy record is created

        Args:
            db: Database session
            project_id: Project ID
            energy_kwh: Energy generated
            co2_kg: CO2 avoided
        """
        # Get project
        result = await db.execute(
            select(Project).where(Project.id == project_id)
        )
        project = result.scalar_one_or_none()

        if not project:
            return

        # Get all ownerships
        result = await db.execute(
            select(TokenOwnership).where(TokenOwnership.project_id == project_id)
        )
        ownerships = result.scalars().all()

        if not ownerships:
            return

        total_tokens_sold = sum(o.quantity for o in ownerships)
        if total_tokens_sold == 0:
            return

        # Calculate income for the day
        daily_gross_income = energy_kwh * project.electricity_rate_usd
        daily_investor_share = daily_gross_income * (project.lease_rate / 100)

        # Distribute proportionally
        for ownership in ownerships:
            proportion = Decimal(ownership.quantity) / Decimal(total_tokens_sold)

            # Energy share
            energy_share = energy_kwh * proportion
            ownership.total_energy_kwh += energy_share

            # Income share
            income_share = daily_investor_share * proportion
            ownership.total_income_usd += income_share

            # CO2 share
            co2_share = co2_kg * proportion
            ownership.total_co2_kg += co2_share

            ownership.updated_at = datetime.utcnow()

        await db.commit()

        logger.info(
            f"Updated returns for project {project_id}: "
            f"{energy_kwh} kWh distributed among {len(ownerships)} holders"
        )

    @staticmethod
    async def get_token_balance(
        db: AsyncSession,
        wallet_address: str,
        project_id: UUID
    ) -> int:
        """
        Get token balance for a specific project

        Args:
            db: Database session
            wallet_address: Wallet address
            project_id: Project ID

        Returns:
            Token quantity
        """
        wallet_lower = wallet_address.lower()

        result = await db.execute(
            select(TokenOwnership.quantity).where(
                and_(
                    TokenOwnership.project_id == project_id,
                    TokenOwnership.owner_wallet == wallet_lower
                )
            )
        )

        quantity = result.scalar_one_or_none()
        return quantity if quantity else 0
