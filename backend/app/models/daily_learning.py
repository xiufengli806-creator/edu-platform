"""Timestamped word and character activity for the home page."""
from sqlalchemy import Column, DateTime, Index, Integer, String

from app.models.base import Base


class DailyLearningEvent(Base):
    __tablename__ = "daily_learning_events"
    __table_args__ = (Index("ix_daily_learning_owner_time", "kind", "owner_id", "occurred_at"),)

    id = Column(Integer, primary_key=True)
    kind = Column(String(12), nullable=False)
    # Vocabulary records use Student.id, character records use User.id.
    owner_id = Column(String(36), nullable=False)
    item = Column(String(120), nullable=False)
    occurred_at = Column(DateTime, nullable=False)
