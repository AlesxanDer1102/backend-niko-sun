"""
Blockchain synchronization endpoints
"""
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel, Field
from typing import Optional
from uuid import UUID
import logging

from app.api.deps import get_db, get_current_admin_user
from app.blockchain.client import get_blockchain_client
from app.blockchain.event_listener import EventListener
from app.models.user import User
from app.models.project import Project
from sqlalchemy import select

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/sync", tags=["Blockchain Sync"])


class SyncRequest(BaseModel):
    """Request for manual blockchain sync"""
    project_id: Optional[UUID] = None
    from_block: Optional[int] = Field(None, gt=0, description="Starting block number")
    to_block: Optional[int] = Field(None, gt=0, description="Ending block number")


class SyncResponse(BaseModel):
    """Response after blockchain sync"""
    success: bool
    synced_events: int
    events: dict
    last_synced_block: int
    message: str = "Blockchain sync completed successfully"


@router.post("/blockchain", response_model=SyncResponse)
async def sync_blockchain(
    sync_data: SyncRequest,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(get_current_admin_user)
):
    """
    Manually trigger blockchain synchronization

    **Admin only**

    Fetches events from the smart contract and syncs them with the database.
    This includes:
    - TokensMinted events
    - TokensTransferred events
    - PayoutDistributed events
    - EnergyRecorded events

    - **project_id**: Optional UUID to sync specific project only
    - **from_block**: Optional starting block (defaults to last synced)
    - **to_block**: Optional ending block (defaults to latest)
    """
    try:
        # Get blockchain client
        blockchain = get_blockchain_client()

        if not blockchain.is_connected():
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Blockchain client not connected. Please check configuration."
            )

        # Get project contract token ID if project_id provided
        contract_project_id = None
        if sync_data.project_id:
            project_result = await db.execute(
                select(Project).where(Project.id == sync_data.project_id)
            )
            project = project_result.scalar_one_or_none()

            if not project:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Project not found"
                )

            if not project.contract_token_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Project does not have a contract token ID"
                )

            contract_project_id = project.contract_token_id

        # Initialize event listener
        listener = EventListener(blockchain)

        # Sync events
        event_counts = await listener.sync_events(
            db=db,
            from_block=sync_data.from_block,
            to_block=sync_data.to_block,
            project_id=contract_project_id
        )

        total_synced = sum(event_counts.values())
        last_block = listener.last_synced_block

        logger.info(f"Synced {total_synced} events up to block {last_block}")

        return SyncResponse(
            success=True,
            synced_events=total_synced,
            events=event_counts,
            last_synced_block=last_block,
            message=f"Successfully synced {total_synced} events"
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error syncing blockchain: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to sync blockchain: {str(e)}"
        )


@router.get("/blockchain", response_model=SyncResponse)
async def sync_blockchain_get(
    project_id: Optional[UUID] = Query(None, description="Filter by project ID"),
    from_block: Optional[int] = Query(None, gt=0, description="Starting block number"),
    to_block: Optional[int] = Query(None, gt=0, description="Ending block number"),
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(get_current_admin_user)
):
    """
    Manually trigger blockchain synchronization (GET method)

    **Admin only**

    Same as POST /sync/blockchain but using GET with query parameters.
    Useful for simple manual triggers.
    """
    sync_data = SyncRequest(
        project_id=project_id,
        from_block=from_block,
        to_block=to_block
    )

    return await sync_blockchain(sync_data, db, admin)


@router.get("/status")
async def get_sync_status(
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(get_current_admin_user)
):
    """
    Get blockchain synchronization status

    **Admin only**

    Returns current blockchain status including:
    - Connection status
    - Latest block number
    - Chain ID
    - Contract address
    """
    try:
        blockchain = get_blockchain_client()

        if not blockchain.is_connected():
            return {
                "connected": False,
                "message": "Blockchain client not connected"
            }

        current_block = blockchain.get_block_number()

        return {
            "connected": True,
            "network": blockchain.w3.eth.chain_id if blockchain.w3 else None,
            "current_block": current_block,
            "contract_address": blockchain.contract_address,
            "rpc_url": blockchain.w3.provider.endpoint_uri if blockchain.w3 else None
        }

    except Exception as e:
        logger.error(f"Error getting sync status: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get sync status: {str(e)}"
        )


@router.get("/balance/{wallet_address}")
async def get_wallet_balance(
    wallet_address: str,
    project_id: Optional[UUID] = Query(None, description="Filter by project ID"),
    db: AsyncSession = Depends(get_db)
):
    """
    Get token balance from blockchain for a wallet address

    Public endpoint

    - **wallet_address**: Ethereum/Polygon wallet address
    - **project_id**: Optional project UUID to get specific project balance
    """
    try:
        blockchain = get_blockchain_client()

        if not blockchain.is_connected():
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Blockchain client not connected"
            )

        # Validate wallet address format
        if not wallet_address.startswith('0x') or len(wallet_address) != 42:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid wallet address format"
            )

        result = {
            "wallet_address": wallet_address.lower(),
            "balances": []
        }

        if project_id:
            # Get specific project balance
            project_result = await db.execute(
                select(Project).where(Project.id == project_id)
            )
            project = project_result.scalar_one_or_none()

            if not project:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Project not found"
                )

            if not project.contract_token_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Project does not have a contract token ID"
                )

            balance = blockchain.get_token_balance(
                wallet_address,
                project.contract_token_id
            )

            result["balances"].append({
                "project_id": str(project.id),
                "project_name": project.name,
                "contract_token_id": project.contract_token_id,
                "balance": balance
            })

            result["total_balance"] = balance

        else:
            # Get all projects with contract addresses
            projects_result = await db.execute(
                select(Project).where(Project.contract_token_id.is_not(None))
            )
            projects = projects_result.scalars().all()

            total = 0
            for project in projects:
                try:
                    balance = blockchain.get_token_balance(
                        wallet_address,
                        project.contract_token_id
                    )

                    if balance > 0:
                        result["balances"].append({
                            "project_id": str(project.id),
                            "project_name": project.name,
                            "contract_token_id": project.contract_token_id,
                            "balance": balance
                        })
                        total += balance

                except Exception as e:
                    logger.warning(f"Failed to get balance for project {project.id}: {str(e)}")

            result["total_balance"] = total

        return result

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting wallet balance: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get wallet balance: {str(e)}"
        )
