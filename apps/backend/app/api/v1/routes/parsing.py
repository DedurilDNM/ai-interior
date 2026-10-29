from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.schemas.job import JobResponse
from app.services.parsing_service import parsing_service

router = APIRouter()


@router.post("/{project_id}/parse", response_model=JobResponse, status_code=201)
async def parse_plan(project_id: str, db: Session = Depends(get_db)):
    try:
        job = await parsing_service.start_parsing(db, project_id)
        return job
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Parsing failed: {str(e)}")


@router.get("/{project_id}/jobs", response_model=list[JobResponse])
def get_project_jobs(project_id: str, db: Session = Depends(get_db)):
    jobs = parsing_service.get_project_jobs(db, project_id)
    return jobs
