"""
Project endpoints
"""
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional
from uuid import UUID
import math

from app.api.deps import get_db, get_current_admin_user, get_optional_user
from app.schemas.project import (
    ProjectCreate,
    ProjectUpdate,
    ProjectResponse,
    ProjectWithMetrics,
    ProjectListResponse
)
from app.services.project_service import ProjectService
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
