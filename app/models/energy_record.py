"""
Energy Record model - Daily energy generation data
"""
from sqlalchemy import (
    Column, String, Date, Numeric, DateTime, ForeignKey, UniqueConstraint, Enum
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from datetime import datetime
import uuid
import enum

from app.core.database import Base


class EnergySource(str, enum.Enum):
    """Source of energy data"""
    SIMULATED = "simulated"  # Simulated using NASA API
    API = "api"  # Real API data
    MANUAL = "manual"  # Manually entered
    IOT_SENSOR = "iot_sensor"  # IoT device reading


class EnergyRecord(Base):
    """
    Daily energy generation records for projects
    """

    __tablename__ = "energy_records"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    # Foreign key
    project_id = Column(
        UUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    # Date and measurement
    date = Column(Date, nullable=False, index=True)
    energy_kwh = Column(Numeric(10, 4), nullable=False)  # Energy generated that day

    # Environmental data (optional)
    solar_irradiance = Column(Numeric(10, 4), nullable=True)  # kWh/m²/day
    temperature_avg = Column(Numeric(5, 2), nullable=True)  # Average temperature in °C

    # Data source
    source = Column(
        Enum(EnergySource, name="energy_source", create_type=True),
        nullable=False,
        default=EnergySource.SIMULATED
    )

    # Timestamp
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    project = relationship("Project", back_populates="energy_records")

    # Unique constraint: one record per project per day
    __table_args__ = (
        UniqueConstraint("project_id", "date", name="uq_project_date"),
    )

    def __repr__(self):
        return f"<EnergyRecord {self.date} - {self.energy_kwh} kWh>"
