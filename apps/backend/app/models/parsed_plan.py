from sqlalchemy import Column, String, Integer, Boolean, JSON, ForeignKey
from sqlalchemy.orm import relationship
from app.models.base import Base, TimestampMixin, generate_uuid


class ParsedPlan(Base, TimestampMixin):
    __tablename__ = "parsed_plans"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    version = Column(Integer, default=1, nullable=False)
    is_confirmed = Column(Boolean, default=False, nullable=False)
    data = Column(JSON, nullable=True)

    project = relationship("Project", back_populates="parsed_plans")
