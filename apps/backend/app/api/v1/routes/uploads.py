import os
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from app.core.config import settings
from app.core.database import get_db
from app.models.project import Project
from app.models.uploaded_plan import UploadedPlan
from app.schemas.upload import UploadResponse, UploadListResponse
from app.services.storage_service import storage_service

router = APIRouter()

ALLOWED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg"}


@router.post("/{project_id}/upload-plan", response_model=UploadResponse, status_code=201)
async def upload_plan(
    project_id: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail=f"File type not allowed: {ext}")

    meta = await storage_service.save_upload(project_id, file)

    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if meta["file_size"] > max_bytes:
        storage_service.delete_file(meta["file_path"])
        raise HTTPException(status_code=400, detail=f"File too large. Max {settings.MAX_UPLOAD_SIZE_MB} MB")

    uploaded = UploadedPlan(project_id=project_id, **meta)
    db.add(uploaded)
    project.status = "uploaded"
    db.commit()
    db.refresh(uploaded)
    return uploaded


@router.get("/{project_id}/uploads", response_model=UploadListResponse)
def list_uploads(project_id: str, db: Session = Depends(get_db)):
    uploads = db.query(UploadedPlan).filter(
        UploadedPlan.project_id == project_id
    ).order_by(UploadedPlan.uploaded_at.desc()).all()
    return UploadListResponse(items=uploads, total=len(uploads))


@router.get("/{project_id}/uploads/{upload_id}/file")
def get_upload_file(project_id: str, upload_id: str, db: Session = Depends(get_db)):
    upload = db.query(UploadedPlan).filter(
        UploadedPlan.id == upload_id,
        UploadedPlan.project_id == project_id,
    ).first()
    if not upload:
        raise HTTPException(status_code=404, detail="Upload not found")
    if not os.path.exists(upload.file_path):
        raise HTTPException(status_code=404, detail="File not found on disk")
    return FileResponse(
        upload.file_path,
        filename=upload.original_filename,
        media_type=f"image/{upload.file_type}" if upload.file_type != "pdf" else "application/pdf",
    )
