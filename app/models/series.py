import uuid

from app.config import Base
from sqlalchemy import Column, Integer, String, Date, DateTime, Text, Uuid
from sqlalchemy.orm import relationship


class Series(Base):
    __tablename__ = "dim_series"

    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    serie_id = Column(String(100), unique=True, nullable=False)
    realtime_start = Column(Date, nullable=False)
    source = Column(String(100), nullable=False)
    description = Column(Text, nullable=False)
    frequency = Column(String(100), nullable=False)
    units = Column(String(100), nullable=False)
    last_updated = Column(DateTime, nullable=False)
    popularity = Column(Integer, index=True)
    observations = relationship(
        "Observation",
        back_populates="series"
    )
    etl_runs = relationship(
        "EtlRunLog",
        back_populates="series"
    )
