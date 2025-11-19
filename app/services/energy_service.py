"""
Energy service - Business logic for energy record management
"""
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, desc
from fastapi import HTTPException, status
from typing import Optional, List, Tuple
from uuid import UUID
from datetime import date, datetime
from decimal import Decimal

from app.models.energy_record import EnergyRecord
from app.models.project import Project
from app.models.token_ownership import TokenOwnership
from app.schemas.energy import EnergyRecordCreate


class EnergyService:
    """Energy record management service"""

    @staticmethod
    async def create_energy_record(
        db: AsyncSession,
        project_id: UUID,
        energy_data: EnergyRecordCreate
    ) -> Tuple[EnergyRecord, dict]:
        """
        Create a new energy record and distribute returns to token holders

        Args:
            db: Database session
            project_id: Project UUID
            energy_data: Energy record creation data

        Returns:
            Tuple of (created energy record, distribution info)

        Raises:
            HTTPException: If project not found or record already exists
        """
        # Verify project exists
        project = await db.execute(
            select(Project).where(Project.id == project_id)
        )
        project = project.scalar_one_or_none()

        if not project:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Project not found"
            )

        # Check if record for this date already exists
        existing = await db.execute(
            select(EnergyRecord).where(
                and_(
                    EnergyRecord.project_id == project_id,
                    EnergyRecord.date == energy_data.date
                )
            )
        )
        if existing.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Energy record for date {energy_data.date} already exists"
            )

        # Create energy record
        energy_record = EnergyRecord(
            project_id=project_id,
            date=energy_data.date,
            energy_kwh=energy_data.energy_kwh,
            solar_irradiance=energy_data.solar_irradiance,
            temperature_avg=energy_data.temperature_avg,
            source=energy_data.source
        )

        db.add(energy_record)

        # Calculate CO2 savings (avg 0.5 kg CO2 per kWh)
        co2_kg = energy_data.energy_kwh * Decimal("0.5")

        # Update project totals
        project.total_energy_kwh += energy_data.energy_kwh
        project.total_co2_kg += co2_kg

        # Calculate income
        daily_income = energy_data.energy_kwh * project.electricity_rate_usd
        investor_share = daily_income * (project.lease_rate / Decimal("100"))
        project.total_income_usd += investor_share

        # Distribute returns to token holders
        distribution_info = await EnergyService._distribute_returns(
            db, project, energy_data.energy_kwh, co2_kg, investor_share
        )

        await db.commit()
        await db.refresh(energy_record)

        return energy_record, distribution_info

    @staticmethod
    async def _distribute_returns(
        db: AsyncSession,
        project: Project,
        energy_kwh: Decimal,
        co2_kg: Decimal,
        income_usd: Decimal
    ) -> dict:
        """
        Distribute energy, CO2, and income to token holders proportionally

        Args:
            db: Database session
            project: Project model
            energy_kwh: Energy generated
            co2_kg: CO2 saved
            income_usd: Income for investors

        Returns:
            Distribution statistics
        """
        # Get all token ownerships for this project
        result = await db.execute(
            select(TokenOwnership).where(
                TokenOwnership.project_id == project.id
            )
        )
        ownerships = result.scalars().all()

        if not ownerships or project.total_tokens == 0:
            return {
                "total_income_distributed": 0,
                "investors_affected": 0
            }

        total_tokens_sold = sum(o.quantity for o in ownerships)

        # Distribute proportionally
        for ownership in ownerships:
            proportion = Decimal(ownership.quantity) / Decimal(total_tokens_sold)

            ownership.total_energy_kwh += energy_kwh * proportion
            ownership.total_income_usd += income_usd * proportion
            ownership.total_co2_kg += co2_kg * proportion

        return {
            "total_income_distributed": float(income_usd),
            "investors_affected": len(ownerships),
            "total_tokens_sold": total_tokens_sold
        }

    @staticmethod
    async def get_energy_history(
        db: AsyncSession,
        project_id: UUID,
        from_date: Optional[date] = None,
        to_date: Optional[date] = None
    ) -> Tuple[List[EnergyRecord], dict]:
        """
        Get energy history for a project with optional date range

        Args:
            db: Database session
            project_id: Project UUID
            from_date: Start date (optional)
            to_date: End date (optional)

        Returns:
            Tuple of (list of energy records, summary statistics)
        """
        # Build query
        query = select(EnergyRecord).where(
            EnergyRecord.project_id == project_id
        )

        # Add date filters
        if from_date:
            query = query.where(EnergyRecord.date >= from_date)
        if to_date:
            query = query.where(EnergyRecord.date <= to_date)

        # Order by date descending
        query = query.order_by(desc(EnergyRecord.date))

        # Execute query
        result = await db.execute(query)
        records = result.scalars().all()

        # Calculate summary statistics
        if records:
            total_energy = sum(r.energy_kwh for r in records)
            avg_energy = total_energy / len(records)
            max_energy = max(r.energy_kwh for r in records)
            min_energy = min(r.energy_kwh for r in records)

            summary = {
                "total_energy_kwh": float(total_energy),
                "avg_daily_energy_kwh": float(avg_energy),
                "max_daily_energy_kwh": float(max_energy),
                "min_daily_energy_kwh": float(min_energy),
                "total_days": len(records)
            }
        else:
            summary = {
                "total_energy_kwh": 0,
                "avg_daily_energy_kwh": 0,
                "max_daily_energy_kwh": 0,
                "min_daily_energy_kwh": 0,
                "total_days": 0
            }

        return list(records), summary

    @staticmethod
    async def get_latest_energy_records(
        db: AsyncSession,
        project_id: UUID,
        limit: int = 30
    ) -> List[EnergyRecord]:
        """
        Get latest energy records for a project

        Args:
            db: Database session
            project_id: Project UUID
            limit: Maximum number of records to return

        Returns:
            List of energy records
        """
        result = await db.execute(
            select(EnergyRecord)
            .where(EnergyRecord.project_id == project_id)
            .order_by(desc(EnergyRecord.date))
            .limit(limit)
        )
        return result.scalars().all()

    @staticmethod
    async def delete_energy_record(
        db: AsyncSession,
        record_id: UUID
    ) -> bool:
        """
        Delete an energy record (admin only)

        Args:
            db: Database session
            record_id: Energy record UUID

        Returns:
            True if deleted successfully
        """
        result = await db.execute(
            select(EnergyRecord).where(EnergyRecord.id == record_id)
        )
        record = result.scalar_one_or_none()

        if not record:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Energy record not found"
            )

        await db.delete(record)
        await db.commit()
        return True
