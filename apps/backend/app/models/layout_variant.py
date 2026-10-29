from sqlalchemy import Column, String, Integer, JSON, ForeignKey, Boolean
from sqlalchemy.orm import relationship
from app.models.base import Base, TimestampMixin, generate_uuid


class LayoutVariant(Base, TimestampMixin):
    __tablename__ = "layout_variants"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    variant_number = Column(Integer, default=1, nullable=False)
    is_selected = Column(Boolean, default=False, nullable=False)
    furniture = Column(JSON, nullable=True)  # list of placed furniture items
    style_id = Column(String(50), nullable=False)

    project = relationship("Project", back_populates="layout_variants")
