"""
Парсинг плана — фоновая задача.

POST /parse только создаёт задачу и сразу отвечает; распознавание идёт в
отдельном рабочем потоке, фронт опрашивает статус. Раньше `run()` вызывался
синхронно внутри async-обработчика и на время YOLO замораживал весь сервер,
а опрос прогресса был бесполезен.

Поток ОДИН: парсинги идут по очереди. YOLO-модель одна на процесс —
параллельный инференс на ней не гарантированно безопасен и удваивает память.

Если распознать не удалось — задача `failed` с понятной причиной. Раньше в
этом случае молча сохранялась выдуманная 3-комнатная квартира (`_mock`), и
пользователь видел её как свой план.
"""

import logging
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.models.parsed_plan import ParsedPlan
from app.models.processing_job import ProcessingJob
from app.models.project import Project
from app.models.uploaded_plan import UploadedPlan

logger = logging.getLogger(__name__)

_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="parse")

ACTIVE_STATUSES = ("queued", "running")

MSG_NO_WALLS = (
    "На изображении не найдено стен. Похоже, это не план квартиры "
    "или он слишком низкого качества — попробуйте другой файл."
)
MSG_INTERNAL = (
    "Не удалось распознать план из-за внутренней ошибки. "
    "Попробуйте ещё раз или загрузите другой файл."
)
MSG_INTERRUPTED = "Сервер перезапустился во время распознавания — запустите его ещё раз."


class ProjectNotFound(Exception):
    pass


class ParsingError(Exception):
    """Причина, по которой план не распознан, — показывается пользователю."""


class ParsingService:

    def start_parsing(self, db: Session, project_id: str) -> ProcessingJob:
        """Создаёт задачу и ставит в очередь. Возвращается сразу."""
        project = db.query(Project).filter(Project.id == project_id).first()
        if not project:
            raise ProjectNotFound(f"Project {project_id} not found")

        if self._latest_upload(db, project_id) is None:
            raise ParsingError("Сначала загрузите план.")

        # не запускаем второй парсинг того же проекта, пока идёт первый
        active = db.query(ProcessingJob).filter(
            ProcessingJob.project_id == project_id,
            ProcessingJob.type == "parse_plan",
            ProcessingJob.status.in_(ACTIVE_STATUSES),
        ).first()
        if active:
            return active

        job = ProcessingJob(
            project_id=project_id,
            type="parse_plan",
            status="queued",
            progress=0,
            stage="queued",
        )
        db.add(job)
        db.commit()
        db.refresh(job)

        _executor.submit(self._run_job, job.id)
        return job

    def _run_job(self, job_id: str) -> None:
        """Рабочий поток. Своя сессия БД: сессия запроса к этому моменту закрыта."""
        db = SessionLocal()
        try:
            job = db.get(ProcessingJob, job_id)
            if job is None:
                return
            project = db.get(Project, job.project_id)
            uploaded = self._latest_upload(db, job.project_id)

            job.status = "running"
            job.started_at = datetime.utcnow()
            db.commit()

            if uploaded is None or not uploaded.file_path:
                raise ParsingError("Сначала загрузите план.")

            from app.parsing.pipeline import parsing_pipeline

            def progress_cb(stage, progress):
                job.stage = stage
                job.progress = progress
                db.commit()

            logger.info(f"Parsing: {uploaded.file_path}")
            result = parsing_pipeline.run(uploaded.file_path, progress_callback=progress_cb)

            if not result.get("walls"):
                raise ParsingError(MSG_NO_WALLS)

            existing = db.query(ParsedPlan).filter(
                ParsedPlan.project_id == project.id
            ).count()
            db.add(ParsedPlan(
                project_id=project.id,
                version=existing + 1,
                is_confirmed=False,
                data=result,
            ))
            project.status = "parsed"
            job.status = "completed"
            job.progress = 100
            job.stage = "done"
            job.finished_at = datetime.utcnow()
            db.commit()

        except ParsingError as e:
            logger.warning(f"Parsing job {job_id} failed: {e}")
            self._fail(db, job_id, str(e))
        except Exception:
            logger.exception(f"Parsing job {job_id} crashed")
            self._fail(db, job_id, MSG_INTERNAL)
        finally:
            db.close()

    def _fail(self, db: Session, job_id: str, message: str) -> None:
        # Статус проекта не трогаем: неудачный ПЕРЕпарсинг не должен помечать
        # проект с уже хорошим планом как сломанный. Причина — в задаче.
        db.rollback()
        job = db.get(ProcessingJob, job_id)
        if job is None:
            return
        job.status = "failed"
        job.stage = "error"
        job.error_message = message
        job.finished_at = datetime.utcnow()
        db.commit()

    def fail_interrupted_jobs(self) -> int:
        """На старте сервера: задачи, оставшиеся queued/running, уже никто не
        выполнит (поток умер вместе с процессом) — помечаем прерванными,
        иначе фронт ждал бы их вечно."""
        db = SessionLocal()
        try:
            stale = db.query(ProcessingJob).filter(
                ProcessingJob.status.in_(ACTIVE_STATUSES)
            ).all()
            for job in stale:
                job.status = "failed"
                job.stage = "error"
                job.error_message = MSG_INTERRUPTED
                job.finished_at = datetime.utcnow()
            db.commit()
            return len(stale)
        finally:
            db.close()

    @staticmethod
    def _latest_upload(db: Session, project_id: str):
        return db.query(UploadedPlan).filter(
            UploadedPlan.project_id == project_id
        ).order_by(UploadedPlan.uploaded_at.desc()).first()

    def get_job(self, db, job_id):
        return db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()

    def get_project_jobs(self, db, project_id):
        return db.query(ProcessingJob).filter(
            ProcessingJob.project_id == project_id
        ).order_by(ProcessingJob.created_at.desc()).all()


parsing_service = ParsingService()
