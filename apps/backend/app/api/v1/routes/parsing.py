from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.schemas.job import JobResponse
from app.services.parsing_service import ParsingError, ProjectNotFound, parsing_service

router = APIRouter()


@router.post("/{project_id}/parse", response_model=JobResponse, status_code=202)
def parse_plan(project_id: str, db: Session = Depends(get_db)):
    """Ставит распознавание в очередь и сразу возвращает задачу.
    Статус — GET /{project_id}/jobs/{job_id}."""
    try:
        return parsing_service.start_parsing(db, project_id)
    except ProjectNotFound as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ParsingError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/{project_id}/jobs", response_model=list[JobResponse])
def get_project_jobs(project_id: str, db: Session = Depends(get_db)):
    return parsing_service.get_project_jobs(db, project_id)


@router.get("/{project_id}/jobs/{job_id}", response_model=JobResponse)
def get_job(project_id: str, job_id: str, db: Session = Depends(get_db)):
    job = parsing_service.get_job(db, job_id)
    if job is None or job.project_id != project_id:
        raise HTTPException(status_code=404, detail="Job not found")
    return job
