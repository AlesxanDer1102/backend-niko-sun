"""
Blockchain event listener for synchronizing on-chain events with database
"""
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from typing import Dict, List, Optional
from decimal import Decimal
from datetime import datetime
import logging
import asyncio

from app.blockchain.client import BlockchainClient
from app.models.transaction import Transaction, TransactionType, TransactionStatus
from app.models.token_ownership import TokenOwnership
from app.models.project import Project
from app.models.user import User

logger = logging.getLogger(__name__)


class EventListener:
    """
    Listens to blockchain events and syncs with database
    """

    def __init__(self, blockchain_client: BlockchainClient):
        """
        Initialize event listener

        Args:
            blockchain_client: Initialized blockchain client
        """
        self.client = blockchain_client
        self.last_synced_block = 0

    async def sync_events(
        self,
        db: AsyncSession,
        from_block: Optional[int] = None,
        to_block: Optional[int] = None,
        project_id: Optional[int] = None
    ) -> Dict[str, int]:
        """
        Sync all events from blockchain to database

        Args:
            db: Database session
            from_block: Starting block (defaults to last_synced_block)
            to_block: Ending block (defaults to latest)
            project_id: Optional project filter

        Returns:
            Dictionary with counts of synced events by type
        """
        if not self.client.is_connected():
            raise RuntimeError("Blockchain client not connected")

        from_block = from_block or self.last_synced_block
        to_block = to_block or self.client.get_block_number()

        logger.info(f"Syncing events from block {from_block} to {to_block}")

        counts = {
            "mints": 0,
            "transfers": 0,
            "payouts": 0,
            "energy_records": 0
        }

        # Sync TokensMinted events
        mints = await self._sync_mint_events(
            db, from_block, to_block, project_id
        )
        counts["mints"] = mints

        # Sync TokensTransferred events
        transfers = await self._sync_transfer_events(
            db, from_block, to_block, project_id
        )
        counts["transfers"] = transfers

        # Sync PayoutDistributed events
        payouts = await self._sync_payout_events(
            db, from_block, to_block, project_id
        )
        counts["payouts"] = payouts

        # Sync EnergyRecorded events
        energy = await self._sync_energy_events(
            db, from_block, to_block, project_id
        )
        counts["energy_records"] = energy

        # Update last synced block
        self.last_synced_block = to_block

        logger.info(f"✓ Synced events: {counts}")
        return counts

    async def _sync_mint_events(
        self,
        db: AsyncSession,
        from_block: int,
        to_block: int,
        project_id: Optional[int] = None
    ) -> int:
        """
        Sync TokensMinted events

        Event signature: TokensMinted(address indexed to, uint256 projectId, uint256 amount)
        """
        try:
            filters = {"projectId": project_id} if project_id else None

            events = self.client.get_events(
                "TokensMinted",
                from_block=from_block,
                to_block=to_block,
                filters=filters
            )

            count = 0
            for event in events:
                args = event["args"]
                tx_hash = event["transaction_hash"]

                # Check if transaction already exists
                existing = await db.execute(
                    select(Transaction).where(Transaction.tx_hash == tx_hash)
                )
                if existing.scalar_one_or_none():
                    continue

                # Get project from database
                project_result = await db.execute(
                    select(Project).where(
                        Project.contract_token_id == args["projectId"]
                    )
                )
                project = project_result.scalar_one_or_none()

                if not project:
                    logger.warning(f"Project {args['projectId']} not found in database")
                    continue

                # Get or create token ownership
                to_wallet = args["to"].lower()
                ownership_result = await db.execute(
                    select(TokenOwnership).where(
                        and_(
                            TokenOwnership.project_id == project.id,
                            TokenOwnership.owner_wallet == to_wallet
                        )
                    )
                )
                ownership = ownership_result.scalar_one_or_none()

                if ownership:
                    ownership.quantity += args["amount"]
                    ownership.last_blockchain_sync = datetime.utcnow()
                else:
                    # Try to find user by wallet
                    user_result = await db.execute(
                        select(User).where(User.wallet_address == to_wallet)
                    )
                    user = user_result.scalar_one_or_none()

                    ownership = TokenOwnership(
                        project_id=project.id,
                        user_id=user.id if user else None,
                        owner_wallet=to_wallet,
                        quantity=args["amount"],
                        last_blockchain_sync=datetime.utcnow()
                    )
                    db.add(ownership)

                # Create transaction record
                transaction = Transaction(
                    project_id=project.id,
                    user_id=ownership.user_id,
                    type=TransactionType.MINT,
                    quantity=args["amount"],
                    amount_usd=args["amount"] * project.token_price_usd,
                    tx_hash=tx_hash,
                    to_wallet=to_wallet,
                    block_number=event["block_number"],
                    status=TransactionStatus.CONFIRMED,
                    metadata={
                        "event": "TokensMinted",
                        "project_name": project.name
                    }
                )
                db.add(transaction)
                count += 1

            if count > 0:
                await db.commit()

            return count

        except Exception as e:
            logger.error(f"Error syncing mint events: {str(e)}")
            await db.rollback()
            return 0

    async def _sync_transfer_events(
        self,
        db: AsyncSession,
        from_block: int,
        to_block: int,
        project_id: Optional[int] = None
    ) -> int:
        """
        Sync TokensTransferred events

        Event signature: TokensTransferred(address indexed from, address indexed to, uint256 projectId, uint256 amount)
        """
        try:
            filters = {"projectId": project_id} if project_id else None

            events = self.client.get_events(
                "TokensTransferred",
                from_block=from_block,
                to_block=to_block,
                filters=filters
            )

            count = 0
            for event in events:
                args = event["args"]
                tx_hash = event["transaction_hash"]

                # Check if transaction already exists
                existing = await db.execute(
                    select(Transaction).where(Transaction.tx_hash == tx_hash)
                )
                if existing.scalar_one_or_none():
                    continue

                # Get project
                project_result = await db.execute(
                    select(Project).where(
                        Project.contract_token_id == args["projectId"]
                    )
                )
                project = project_result.scalar_one_or_none()

                if not project:
                    continue

                from_wallet = args["from"].lower()
                to_wallet = args["to"].lower()
                amount = args["amount"]

                # Update from ownership
                from_ownership = await db.execute(
                    select(TokenOwnership).where(
                        and_(
                            TokenOwnership.project_id == project.id,
                            TokenOwnership.owner_wallet == from_wallet
                        )
                    )
                )
                from_own = from_ownership.scalar_one_or_none()
                if from_own:
                    from_own.quantity -= amount
                    from_own.last_blockchain_sync = datetime.utcnow()

                # Update to ownership
                to_ownership = await db.execute(
                    select(TokenOwnership).where(
                        and_(
                            TokenOwnership.project_id == project.id,
                            TokenOwnership.owner_wallet == to_wallet
                        )
                    )
                )
                to_own = to_ownership.scalar_one_or_none()

                if to_own:
                    to_own.quantity += amount
                    to_own.last_blockchain_sync = datetime.utcnow()
                else:
                    # Create new ownership
                    user_result = await db.execute(
                        select(User).where(User.wallet_address == to_wallet)
                    )
                    user = user_result.scalar_one_or_none()

                    to_own = TokenOwnership(
                        project_id=project.id,
                        user_id=user.id if user else None,
                        owner_wallet=to_wallet,
                        quantity=amount,
                        last_blockchain_sync=datetime.utcnow()
                    )
                    db.add(to_own)

                # Create transaction record
                transaction = Transaction(
                    project_id=project.id,
                    type=TransactionType.TRANSFER,
                    quantity=amount,
                    tx_hash=tx_hash,
                    from_wallet=from_wallet,
                    to_wallet=to_wallet,
                    block_number=event["block_number"],
                    status=TransactionStatus.CONFIRMED,
                    metadata={
                        "event": "TokensTransferred",
                        "project_name": project.name
                    }
                )
                db.add(transaction)
                count += 1

            if count > 0:
                await db.commit()

            return count

        except Exception as e:
            logger.error(f"Error syncing transfer events: {str(e)}")
            await db.rollback()
            return 0

    async def _sync_payout_events(
        self,
        db: AsyncSession,
        from_block: int,
        to_block: int,
        project_id: Optional[int] = None
    ) -> int:
        """
        Sync PayoutDistributed events

        Event signature: PayoutDistributed(uint256 indexed projectId, uint256 amount)
        """
        try:
            filters = {"projectId": project_id} if project_id else None

            events = self.client.get_events(
                "PayoutDistributed",
                from_block=from_block,
                to_block=to_block,
                filters=filters
            )

            count = 0
            for event in events:
                args = event["args"]
                tx_hash = event["transaction_hash"]

                # Check if transaction already exists
                existing = await db.execute(
                    select(Transaction).where(Transaction.tx_hash == tx_hash)
                )
                if existing.scalar_one_or_none():
                    continue

                # Get project
                project_result = await db.execute(
                    select(Project).where(
                        Project.contract_token_id == args["projectId"]
                    )
                )
                project = project_result.scalar_one_or_none()

                if not project:
                    continue

                # Create transaction record
                transaction = Transaction(
                    project_id=project.id,
                    type=TransactionType.PAYOUT,
                    amount_usd=Decimal(str(args["amount"])),
                    tx_hash=tx_hash,
                    block_number=event["block_number"],
                    status=TransactionStatus.CONFIRMED,
                    metadata={
                        "event": "PayoutDistributed",
                        "project_name": project.name
                    }
                )
                db.add(transaction)
                count += 1

            if count > 0:
                await db.commit()

            return count

        except Exception as e:
            logger.error(f"Error syncing payout events: {str(e)}")
            await db.rollback()
            return 0

    async def _sync_energy_events(
        self,
        db: AsyncSession,
        from_block: int,
        to_block: int,
        project_id: Optional[int] = None
    ) -> int:
        """
        Sync EnergyRecorded events

        Event signature: EnergyRecorded(uint256 indexed projectId, uint256 energy, uint256 date)
        """
        try:
            filters = {"projectId": project_id} if project_id else None

            events = self.client.get_events(
                "EnergyRecorded",
                from_block=from_block,
                to_block=to_block,
                filters=filters
            )

            count = 0
            for event in events:
                args = event["args"]
                tx_hash = event["transaction_hash"]

                # Check if transaction already exists
                existing = await db.execute(
                    select(Transaction).where(Transaction.tx_hash == tx_hash)
                )
                if existing.scalar_one_or_none():
                    continue

                # Get project
                project_result = await db.execute(
                    select(Project).where(
                        Project.contract_token_id == args["projectId"]
                    )
                )
                project = project_result.scalar_one_or_none()

                if not project:
                    continue

                # Create transaction record
                transaction = Transaction(
                    project_id=project.id,
                    type=TransactionType.ENERGY_RECORD,
                    energy_kwh=Decimal(str(args["energy"])),
                    tx_hash=tx_hash,
                    block_number=event["block_number"],
                    status=TransactionStatus.CONFIRMED,
                    metadata={
                        "event": "EnergyRecorded",
                        "project_name": project.name,
                        "date": args["date"]
                    }
                )
                db.add(transaction)
                count += 1

            if count > 0:
                await db.commit()

            return count

        except Exception as e:
            logger.error(f"Error syncing energy events: {str(e)}")
            await db.rollback()
            return 0

    async def continuous_sync(
        self,
        db: AsyncSession,
        interval: int = 60,
        project_id: Optional[int] = None
    ):
        """
        Continuously sync events at regular intervals

        Args:
            db: Database session
            interval: Seconds between syncs
            project_id: Optional project filter
        """
        logger.info(f"Starting continuous event sync (interval: {interval}s)")

        while True:
            try:
                await self.sync_events(db, project_id=project_id)
                await asyncio.sleep(interval)
            except Exception as e:
                logger.error(f"Error in continuous sync: {str(e)}")
                await asyncio.sleep(interval)
