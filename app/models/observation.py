from sqlalchemy import Column, Integer, String, Date, Float, ForeignKey, UniqueConstraint, Uuid
from sqlalchemy.orm import relationship
from app.config import Base


class Observation(Base):
    __tablename__ = "fact_economic_observations"
    __table_args__ = (
        UniqueConstraint("series_id", "date", name="uq_observation_serie_date"),
    )

    id = Column(Integer, primary_key=True, index=True)
    series_id = Column(Uuid(as_uuid=True), ForeignKey("dim_series.id"), nullable=False, index=True)
    realtime_start = Column(Date, nullable=False)
    realtime_end = Column(Date, nullable=False)
    date = Column(Date, nullable=False)
    value = Column(Float, nullable=False)

    series = relationship("Series", back_populates="observations")
