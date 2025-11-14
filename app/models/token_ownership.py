"""
Token Ownership model - Tracks who owns which tokens
"""
from sqlalchemy import (
    Column, String, Integer, Numeric, DateTime, ForeignKey, UniqueConstraint
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from datetime import datetime
import uuid

from app.core.database import Base


class TokenOwnership(Base):
    """
    Token ownership tracking
    Links blockchain wallet addresses to projects and tracks their holdings
    """

    __tablename__ = "token_ownership"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    # Foreign keys
    project_id = Column(
        UUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=True,
        index=True
    )

    # Wallet address (source of truth from blockchain)
    owner_wallet = Column(String(42), nullable=False, index=True)

    # Quantity of tokens owned
    quantity = Column(Integer, nullable=False, default=0)

    # Accumulated returns (calculated from energy_records)
    total_energy_kwh = Column(Numeric(15, 4), default=0, nullable=False)
    total_income_usd = Column(Numeric(15, 2), default=0, nullable=False)
    total_co2_kg = Column(Numeric(10, 2), default=0, nullable=False)

    # Blockchain sync
    last_blockchain_sync = Column(DateTime, nullable=True)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(
        DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
        nullable=False
    )

    # Relationships
    project = relationship("Project", back_populates="token_ownerships")
    user = relationship("User", back_populates="token_ownerships")

    # Unique constraint: one record per wallet per project
    __table_args__ = (
        UniqueConstraint("project_id", "owner_wallet", name="uq_project_wallet"),
    )

    def __repr__(self):
        return f"<TokenOwnership {self.owner_wallet[:8]}... - {self.quantity} tokens>"
