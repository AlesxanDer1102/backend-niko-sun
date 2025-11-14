"""
Project service - Business logic for project management
"""
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_
from fastapi import HTTPException, status
from typing import Optional, Tuple, List
from uuid import UUID
from datetime import datetime
from decimal import Decimal

from app.models.project import Project, ProjectStatus
from app.models.token_ownership import TokenOwnership
from app.models.energy_record import EnergyRecord
from app.schemas.project import ProjectCreate, ProjectUpdate


class ProjectService:
    """Project management service"""

    @staticmethod
    async def create_project(
        db: AsyncSession,
        project_data: ProjectCreate
    ) -> Project:
        """
        Create a new solar project

        Args:
            db: Database session
            project_data: Project creation data

        Returns:
            Created project
        """
        project = Project(
            name=project_data.name,
            description=project_data.description,
            location=project_data.location,
            location_lat=project_data.location_lat,
            location_lng=project_data.location_lng,
            capacity_kw=project_data.capacity_kw,
            panel_count=project_data.panel_count,
            installation_date=project_data.installation_date or datetime.now().date(),
            total_tokens=project_data.total_tokens,
            token_price_usd=project_data.token_price_usd,
            lease_rate=project_data.lease_rate,
            electricity_rate_usd=project_data.electricity_rate_usd,
            client_name=project_data.client_name,
            client_type=project_data.client_type,
            status=ProjectStatus.ACTIVE
        )

        db.add(project)
        await db.commit()
        await db.refresh(project)

        return project

    @staticmethod
    async def get_project(db: AsyncSession, project_id: UUID) -> Optional[Project]:
        """Get project by ID"""
        result = await db.execute(
            select(Project).where(Project.id == project_id)
        )
        return result.scalar_one_or_none()

    @staticmethod
    async def get_projects(
        db: AsyncSession,
        skip: int = 0,
        limit: int = 10,
        status: Optional[ProjectStatus] = None
    ) -> Tuple[List[Project], int]:
        """
        Get paginated list of projects

        Args:
            db: Database session
            skip: Number of records to skip
            limit: Maximum number of records to return
            status: Optional status filter

        Returns:
            Tuple of (projects list, total count)
        """
        # Build query
        query = select(Project)

        if status:
            query = query.where(Project.status == status)

        # Get total count
        count_query = select(func.count()).select_from(Project)
        if status:
            count_query = count_query.where(Project.status == status)

        total_result = await db.execute(count_query)
        total = total_result.scalar()

        # Get paginated results
        query = query.offset(skip).limit(limit).order_by(Project.created_at.desc())
        result = await db.execute(query)
        projects = result.scalars().all()

        return projects, total

    @staticmethod
    async def update_project(
        db: AsyncSession,
        project_id: UUID,
        project_data: ProjectUpdate
    ) -> Project:
        """
        Update project information

        Args:
            db: Database session
            project_id: Project ID
            project_data: Update data

        Returns:
            Updated project

        Raises:
            HTTPException: If project not found
        """
        project = await ProjectService.get_project(db, project_id)
        if not project:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Project not found"
            )

        # Update fields
        update_data = project_data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(project, field, value)

        project.updated_at = datetime.utcnow()

        await db.commit()
        await db.refresh(project)

        return project

    @staticmethod
    async def get_project_metrics(
        db: AsyncSession,
        project_id: UUID
    ) -> dict:
        """
        Calculate project metrics (tokens sold, investors, etc.)

        Args:
            db: Database session
            project_id: Project ID

        Returns:
            Dictionary with metrics
        """
        project = await ProjectService.get_project(db, project_id)
        if not project:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Project not found"
            )

        # Count tokens sold
        tokens_sold_query = select(func.sum(TokenOwnership.quantity)).where(
            TokenOwnership.project_id == project_id
        )
        result = await db.execute(tokens_sold_query)
        tokens_sold = result.scalar() or 0

        # Count unique investors
        investors_query = select(func.count(func.distinct(TokenOwnership.owner_wallet))).where(
            TokenOwnership.project_id == project_id
        )
        result = await db.execute(investors_query)
        total_investors = result.scalar() or 0

        # Calculate average daily energy (last 30 days)
        avg_energy_query = select(func.avg(EnergyRecord.energy_kwh)).where(
            EnergyRecord.project_id == project_id
        ).limit(30)
        result = await db.execute(avg_energy_query)
        avg_daily_energy = result.scalar() or Decimal(0)

        # Calculate projected annual ROI
        if tokens_sold > 0 and project.token_price_usd > 0:
            investment_per_token = project.token_price_usd
            annual_energy = avg_daily_energy * 365
            annual_income_per_token = (
                annual_energy * project.electricity_rate_usd * (project.lease_rate / 100)
            ) / project.total_tokens if project.total_tokens > 0 else 0

            projected_roi = (
                (annual_income_per_token / investment_per_token) * 100
            ) if investment_per_token > 0 else 0
        else:
            projected_roi = Decimal(0)

        return {
            "tokens_sold": tokens_sold,
            "tokens_available": project.total_tokens - tokens_sold,
            "total_investors": total_investors,
            "avg_daily_energy_kwh": avg_daily_energy,
            "projected_annual_roi": projected_roi
        }

    @staticmethod
    async def update_blockchain_info(
        db: AsyncSession,
        project_id: UUID,
        contract_address: str,
        contract_token_id: int,
        tx_hash: str
    ) -> Project:
        """
        Update project with blockchain deployment information

        Args:
            db: Database session
            project_id: Project ID
            contract_address: Smart contract address
            contract_token_id: Token ID in the contract
            tx_hash: Deployment transaction hash

        Returns:
            Updated project
        """
        project = await ProjectService.get_project(db, project_id)
        if not project:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Project not found"
            )

        project.contract_address = contract_address.lower()
        project.contract_token_id = contract_token_id
        project.updated_at = datetime.utcnow()

        await db.commit()
        await db.refresh(project)

        return project
