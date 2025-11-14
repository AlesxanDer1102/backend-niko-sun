"""
Transaction model - All blockchain and payment transactions
"""
from sqlalchemy import (
    Column, String, Integer, BigInteger, Numeric, DateTime, ForeignKey, Enum, Text
)
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship
from datetime import datetime
import uuid
import enum

from app.core.database import Base


class TransactionType(str, enum.Enum):
    """Transaction types"""
    MINT = "mint"  # Initial token purchase
    TRANSFER = "transfer"  # Token transfer between wallets
    PAYOUT = "payout"  # Income distribution
    ENERGY_RECORD = "energy_record"  # Energy generation record


class TransactionStatus(str, enum.Enum):
    """Transaction status"""
    PENDING = "pending"
    CONFIRMED = "confirmed"
    FAILED = "failed"


class Transaction(Base):
    """
    Transaction model - Records all blockchain and financial operations
    """

    __tablename__ = "transactions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    # Foreign keys
    user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True
    )
    project_id = Column(
        UUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="SET NULL"),
        nullable=True,
        index=True
    )

    # Transaction details
    type = Column(
        Enum(TransactionType, name="transaction_type", create_type=True),
        nullable=False,
        index=True
    )

    # Amounts
    amount_usd = Column(Numeric(15, 2), nullable=True)  # USD amount (for purchases/payouts)
    quantity = Column(Integer, nullable=True)  # Token quantity (for mints/transfers)
    energy_kwh = Column(Numeric(15, 4), nullable=True)  # Energy amount (for records)

    # Blockchain data
    tx_hash = Column(String(66), unique=True, nullable=True, index=True)  # Transaction hash
    from_wallet = Column(String(42), nullable=True, index=True)
    to_wallet = Column(String(42), nullable=True, index=True)
    block_number = Column(BigInteger, nullable=True)
    gas_used = Column(BigInteger, nullable=True)

    # Status
    status = Column(
        Enum(TransactionStatus, name="transaction_status", create_type=True),
        nullable=False,
        default=TransactionStatus.PENDING,
        index=True
    )

    # Metadata (flexible JSON field for additional data)
    metadata = Column(JSONB, nullable=True)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)

    # Relationships
    user = relationship("User", back_populates="transactions")
    project = relationship("Project", back_populates="transactions")

    def __repr__(self):
        return f"<Transaction {self.type.value} - {self.tx_hash[:10] if self.tx_hash else 'pending'}>"
