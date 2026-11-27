from app.config import Base
from sqlalchemy import Column, Integer, String, DateTime, Text, ForeignKey
from sqlalchemy.orm import relationship


class EtlRunLog(Base):
    __tablename__ = "etl_run_log"

    id = Column(Integer, primary_key=True)
    serie_id = Column(String(100), ForeignKey("dim_series.serie_id"), nullable=False, index=True)
    start_time = Column(DateTime, nullable=False)
    end_time = Column(DateTime, nullable=True)
    status = Column(String(20), nullable=False, default="RUNNING")
    records_extracted = Column(Integer, nullable=False, default=0)
    records_transformed = Column(Integer, nullable=False, default=0)
    records_inserted = Column(Integer, nullable=False, default=0)
    records_updated = Column(Integer, nullable=False, default=0)
    records_rejected = Column(Integer, nullable=False, default=0)
    error_message = Column(Text, nullable=True)

    series = relationship("Series", back_populates="etl_runs")
