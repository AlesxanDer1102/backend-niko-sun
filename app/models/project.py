"""
Project model - Solar energy projects
"""
from sqlalchemy import (
    Column, String, Text, Integer, Numeric, Date, DateTime, Enum, Boolean
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from datetime import datetime, date
import uuid
import enum

from app.core.database import Base


class ProjectStatus(str, enum.Enum):
    """Project status"""
    ACTIVE = "active"
    PAUSED = "paused"
    COMPLETED = "completed"
    PENDING = "pending"


class ClientType(str, enum.Enum):
    """Client type for solar project"""
    SCHOOL = "school"
    RESIDENTIAL = "residential"
    COMMERCIAL = "commercial"
    COMMUNITY = "community"


class Project(Base):
    """Solar energy project model"""

    __tablename__ = "projects"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    # Basic info
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    location = Column(String(255), nullable=False)
    location_lat = Column(Numeric(10, 8), nullable=True)
    location_lng = Column(Numeric(11, 8), nullable=True)

    # Technical specifications
    capacity_kw = Column(Numeric(10, 2), nullable=False)  # Installed capacity in kW
    panel_count = Column(Integer, nullable=False)
    installation_date = Column(Date, default=date.today, nullable=False)

    # Tokenization
    total_tokens = Column(Integer, nullable=False)  # Total fractions available
    token_price_usd = Column(Numeric(10, 2), nullable=False)  # Price per token

    # Financial
    lease_rate = Column(Numeric(5, 2), nullable=False)  # % to investor (e.g., 80.00)
    electricity_rate_usd = Column(
        Numeric(10, 4),
        nullable=False
    )  # USD/kWh rate

    # Client information
    client_name = Column(String(255), nullable=True)
    client_type = Column(
        Enum(ClientType, name="client_type", create_type=True),
        nullable=True
    )

    # Blockchain integration
    contract_address = Column(String(42), unique=True, nullable=True, index=True)
    contract_token_id = Column(Integer, nullable=True)  # Token ID in the contract
    blockchain_network = Column(String(50), default="polygon-mumbai")

    # Status
    status = Column(
        Enum(ProjectStatus, name="project_status", create_type=True),
        nullable=False,
        default=ProjectStatus.ACTIVE,
        index=True
    )

    # Accumulated metrics
    total_energy_kwh = Column(Numeric(15, 2), default=0, nullable=False)
    total_income_usd = Column(Numeric(15, 2), default=0, nullable=False)
    total_co2_kg = Column(Numeric(15, 2), default=0, nullable=False)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(
        DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
        nullable=False
    )

    # Relationships
    token_ownerships = relationship(
        "TokenOwnership",
        back_populates="project",
        cascade="all, delete-orphan"
    )
    transactions = relationship(
        "Transaction",
        back_populates="project",
        cascade="all, delete-orphan"
    )
    energy_records = relationship(
        "EnergyRecord",
        back_populates="project",
        cascade="all, delete-orphan",
        order_by="desc(EnergyRecord.date)"
    )

    def __repr__(self):
        return f"<Project {self.name}>"
