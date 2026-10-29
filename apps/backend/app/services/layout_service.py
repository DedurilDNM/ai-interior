from datetime import datetime
from typing import Optional, List
from sqlalchemy.orm import Session
import logging

from app.models.project import Project
from app.models.parsed_plan import ParsedPlan
from app.models.layout_variant import LayoutVariant
from app.models.processing_job import ProcessingJob
from app.services.layout_engine import layout_engine

logger = logging.getLogger(__name__)


class LayoutService:

    async def generate_layouts(self, db: Session, project_id: str) -> List[LayoutVariant]:
        project = db.query(Project).filter(Project.id == project_id).first()
        if not project:
            raise ValueError(f"Project {project_id} not found")

        # Get confirmed parsed plan
        parsed = db.query(ParsedPlan).filter(
            ParsedPlan.project_id == project_id
        ).order_by(ParsedPlan.version.desc()).first()

        if not parsed or not parsed.data:
            raise ValueError("No parsed plan found")

        # Create job
        job = ProcessingJob(
            project_id=project_id,
            type="generate_layout",
            status="running",
            progress=10,
            stage="generating",
            started_at=datetime.utcnow(),
        )
        db.add(job)
        project.status = "layout_generating"
        db.commit()

        try:
            # Generate layout
            furniture = layout_engine.generate(parsed.data, project.style_id)

            job.progress = 80
            job.stage = "saving"
            db.commit()

            # Delete old variants
            db.query(LayoutVariant).filter(
                LayoutVariant.project_id == project_id
            ).delete()

            # Save variant
            variant = LayoutVariant(
                project_id=project_id,
                variant_number=1,
                is_selected=True,
                furniture=furniture,
                style_id=project.style_id,
            )
            db.add(variant)

            project.status = "layout_ready"
            job.status = "completed"
            job.progress = 100
            job.stage = "done"
            job.finished_at = datetime.utcnow()
            db.commit()
            db.refresh(variant)

            logger.info(f"Layout generated: {len(furniture)} items")
            return [variant]

        except Exception as e:
            logger.error(f"Layout generation failed: {e}")
            job.status = "failed"
            job.error_message = str(e)
            job.stage = "error"
            job.finished_at = datetime.utcnow()
            project.status = "failed"
            db.commit()
            raise

    def get_layouts(self, db: Session, project_id: str) -> List[LayoutVariant]:
        return db.query(LayoutVariant).filter(
            LayoutVariant.project_id == project_id
        ).order_by(LayoutVariant.variant_number).all()

    def select_variant(self, db: Session, project_id: str, variant_id: str):
        # Deselect all
        db.query(LayoutVariant).filter(
            LayoutVariant.project_id == project_id
        ).update({"is_selected": False})
        # Select one
        variant = db.query(LayoutVariant).filter(
            LayoutVariant.id == variant_id
        ).first()
        if variant:
            variant.is_selected = True
        db.commit()
        return variant


layout_service = LayoutService()
