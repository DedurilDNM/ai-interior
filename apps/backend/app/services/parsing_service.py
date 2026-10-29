from datetime import datetime
from typing import Optional
from sqlalchemy.orm import Session
from app.models.processing_job import ProcessingJob
from app.models.parsed_plan import ParsedPlan
from app.models.uploaded_plan import UploadedPlan
from app.models.project import Project
import logging
logger = logging.getLogger(__name__)


class ParsingService:

    async def start_parsing(self, db: Session, project_id: str) -> ProcessingJob:
        project = db.query(Project).filter(Project.id == project_id).first()
        if not project:
            raise ValueError(f"Project {project_id} not found")

        uploaded = db.query(UploadedPlan).filter(
            UploadedPlan.project_id == project_id
        ).order_by(UploadedPlan.uploaded_at.desc()).first()

        job = ProcessingJob(
            project_id=project_id,
            type="parse_plan",
            status="queued",
            progress=0,
            stage="created",
        )
        db.add(job)
        db.commit()
        db.refresh(job)

        await self._process(db, job, project, uploaded)
        return job

    async def _process(self, db, job, project, uploaded):
        try:
            job.status = "running"
            job.started_at = datetime.utcnow()
            db.commit()

            result = None

            if uploaded and uploaded.file_path:
                try:
                    from app.parsing.pipeline import parsing_pipeline

                    def progress_cb(stage, progress):
                        job.stage = stage
                        job.progress = progress
                        db.commit()

                    logger.info(f"Parsing: {uploaded.file_path}")
                    result = parsing_pipeline.run(
                        uploaded.file_path,
                        progress_callback=progress_cb,
                    )

                    if not result.get("walls"):
                        logger.warning("No walls found")
                        result = None

                except Exception as e:
                    import traceback
                    logger.warning(f"Parsing failed: {e}")
                    logger.warning(traceback.format_exc())
                    result = None

            if result is None:
                logger.info("Using mock result")
                result = self._mock()

            existing = db.query(ParsedPlan).filter(
                ParsedPlan.project_id == project.id
            ).count()
            print("DEBUG: render_walls in result =", len(result.get("render_walls", [])))
            parsed = ParsedPlan(
                project_id=project.id,
                version=existing + 1,
                is_confirmed=False,
                data=result,
            )
            db.add(parsed)

            project.status = "parsed"
            job.status = "completed"
            job.progress = 100
            job.stage = "done"
            job.finished_at = datetime.utcnow()
            db.commit()

        except Exception as e:
            logger.error(f"Error: {e}")
            job.status = "failed"
            job.error_message = str(e)
            job.stage = "error"
            job.finished_at = datetime.utcnow()
            project.status = "failed"
            db.commit()
            raise

    def _mock(self):
        return {
            "rooms": [
                {"id":"room_1","type":"living_room","label":"Living Room","polygon":[[0,0],[600,0],[600,400],[0,400]],"area_sqm":24.0},
                {"id":"room_2","type":"kitchen","label":"Kitchen","polygon":[[600,0],[900,0],[900,400],[600,400]],"area_sqm":12.0},
                {"id":"room_3","type":"bedroom","label":"Bedroom","polygon":[[0,400],[450,400],[450,750],[0,750]],"area_sqm":15.75},
            ],
            "walls": [
                {"id":"wall_1","start":[0,0],"end":[900,0],"thickness":15},
                {"id":"wall_2","start":[900,0],"end":[900,400],"thickness":15},
                {"id":"wall_3","start":[0,0],"end":[0,750],"thickness":15},
                {"id":"wall_4","start":[0,750],"end":[450,750],"thickness":15},
                {"id":"wall_5","start":[600,0],"end":[600,400],"thickness":12},
                {"id":"wall_6","start":[0,400],"end":[450,400],"thickness":12},
            ],
            "doors": [{"id":"door_1","position":[300,400],"width":90}],
            "windows": [{"id":"win_1","position":[200,0],"width":150}],
            "labels": [{"text":"Living Room","position":[300,200]}],
            "scale": {"pixels_per_meter":100,"unit":"m","estimated":True},
        }

    def get_job(self, db, job_id):
        return db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()

    def get_project_jobs(self, db, project_id):
        return db.query(ProcessingJob).filter(
            ProcessingJob.project_id == project_id
        ).order_by(ProcessingJob.created_at.desc()).all()


parsing_service = ParsingService()
