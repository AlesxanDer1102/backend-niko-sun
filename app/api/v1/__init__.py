"""
API v1 router aggregation
"""
from fastapi import APIRouter

from app.api.v1 import auth, projects, tokens, transactions, sync

# Create main API router
api_router = APIRouter()

# Include all sub-routers
api_router.include_router(auth.router)
api_router.include_router(projects.router)
api_router.include_router(tokens.router)
api_router.include_router(transactions.router)
api_router.include_router(sync.router)
