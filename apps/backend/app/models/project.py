from sqlalchemy import Column, String
from sqlalchemy.orm import relationship
from app.models.base import Base, TimestampMixin, generate_uuid


class Project(Base, TimestampMixin):
    __tablename__ = "projects"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    name = Column(String(255), nullable=False, index=True)
    style_id = Column(String(50), default="minimalism", nullable=False)
    status = Column(String(50), default="draft", nullable=False)

    uploaded_plans = relationship("UploadedPlan", back_populates="project", cascade="all, delete-orphan")
    parsed_plans = relationship("ParsedPlan", back_populates="project", cascade="all, delete-orphan")
    processing_jobs = relationship("ProcessingJob", back_populates="project", cascade="all, delete-orphan")
    layout_variants = relationship("LayoutVariant", back_populates="project", cascade="all, delete-orphan")
