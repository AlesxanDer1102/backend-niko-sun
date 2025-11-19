"""
Project endpoints
"""
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional
from uuid import UUID
from datetime import date
import math

from app.api.deps import get_db, get_current_admin_user, get_optional_user
from app.schemas.project import (
    ProjectCreate,
    ProjectUpdate,
    ProjectResponse,
    ProjectWithMetrics,
    ProjectListResponse
)
from app.schemas.energy import (
    EnergyRecordCreate,
    EnergyRecordResponse,
    EnergyHistoryResponse,
    EnergyRecordWithDistribution
)
from app.services.project_service import ProjectService
from app.services.energy_service import EnergyService
from app.models.user import User
from app.models.project import ProjectStatus

router = APIRouter(prefix="/projects", tags=["Projects"])


@router.get("/", response_model=ProjectListResponse)
async def list_projects(
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(10, ge=1, le=100, description="Items per page"),
    status: Optional[ProjectStatus] = Query(None, description="Filter by status"),
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user)
):
    """
    List all solar projects with pagination

    - **page**: Page number (default: 1)
    - **page_size**: Items per page (default: 10, max: 100)
    - **status**: Optional filter by status (active, paused, completed, pending)

    Public endpoint (authentication optional)
    """
    skip = (page - 1) * page_size

    projects, total = await ProjectService.get_projects(
        db,
        skip=skip,
        limit=page_size,
        status=status
    )

    total_pages = math.ceil(total / page_size) if total > 0 else 0

    return ProjectListResponse(
        items=[ProjectResponse.model_validate(p) for p in projects],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages
    )


@router.get("/{project_id}", response_model=ProjectWithMetrics)
async def get_project(
    project_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    """
    Get detailed project information including metrics

    Returns:
    - Project details
    - Tokens sold/available
    - Total investors
    - Average daily energy
    - Projected ROI
    """
    project = await ProjectService.get_project(db, project_id)

    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found"
        )

    # Get metrics
    metrics = await ProjectService.get_project_metrics(db, project_id)

    # Combine project data with metrics
    project_dict = ProjectResponse.model_validate(project).model_dump()
    project_dict.update(metrics)

    return ProjectWithMetrics(**project_dict)


@router.post("/", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
async def create_project(
    project_data: ProjectCreate,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(get_current_admin_user)
):
    """
    Create a new solar project

    **Admin only**

    Creates project in database. Blockchain deployment happens separately.
    """
    project = await ProjectService.create_project(db, project_data)
    return ProjectResponse.model_validate(project)


@router.put("/{project_id}", response_model=ProjectResponse)
async def update_project(
    project_id: UUID,
    project_data: ProjectUpdate,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(get_current_admin_user)
):
    """
    Update project information

    **Admin only**
    """
    project = await ProjectService.update_project(db, project_id, project_data)
    return ProjectResponse.model_validate(project)


@router.get("/{project_id}/metrics")
async def get_project_metrics(
    project_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    """
    Get project metrics only

    Returns tokens sold, investors, energy stats, ROI projections
    """
    metrics = await ProjectService.get_project_metrics(db, project_id)
    return metrics


@router.post("/{project_id}/energy", response_model=EnergyRecordWithDistribution, status_code=status.HTTP_201_CREATED)
async def create_energy_record(
    project_id: UUID,
    energy_data: EnergyRecordCreate,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(get_current_admin_user)
):
    """
    Create a new energy record for a project

    **Admin only**

    Records daily energy generation and automatically distributes
    returns (energy, income, CO2) to token holders proportionally.

    - **date**: Date of energy generation (cannot be in future)
    - **energy_kwh**: Energy generated in kWh
    - **source**: Source of data (manual, iot_sensor, api, simulated)
    """
    energy_record, distribution = await EnergyService.create_energy_record(
        db, project_id, energy_data
    )

    response = EnergyRecordResponse.model_validate(energy_record)
    return EnergyRecordWithDistribution(
        **response.model_dump(),
        distributions=distribution
    )


@router.get("/{project_id}/energy-history", response_model=EnergyHistoryResponse)
async def get_energy_history(
    project_id: UUID,
    from_date: Optional[date] = Query(None, description="Start date (YYYY-MM-DD)"),
    to_date: Optional[date] = Query(None, description="End date (YYYY-MM-DD)"),
    db: AsyncSession = Depends(get_db)
):
    """
    Get energy generation history for a project

    Returns all energy records within the specified date range,
    along with summary statistics.

    - **from_date**: Optional start date filter
    - **to_date**: Optional end date filter
    """
    # Get project to include name in response
    project = await ProjectService.get_project(db, project_id)

    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found"
        )

    # Get energy history
    records, summary = await EnergyService.get_energy_history(
        db, project_id, from_date, to_date
    )

    return EnergyHistoryResponse(
        project_id=project_id,
        project_name=project.name,
        total_records=len(records),
        records=[EnergyRecordResponse.model_validate(r) for r in records],
        summary=summary
    )
