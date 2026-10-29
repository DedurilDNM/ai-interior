import os

# ============================================================
BASE_DIR = "apps/backend"

directories = [
    "app/api/v1/routes",
    "app/core",
    "app/models",
    "app/schemas",
    "app/services",
    "storage",
]

files = {}

# ─── __init__.py ───
init_paths = [
    "app/__init__.py",
    "app/api/__init__.py",
    "app/api/v1/__init__.py",
    "app/api/v1/routes/__init__.py",
    "app/core/__init__.py",
    "app/models/__init__.py",
    "app/schemas/__init__.py",
    "app/services/__init__.py",
]
for p in init_paths:
    files[p] = ""

# ─── app/main.py ───
files["app/main.py"] = """
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.database import engine, Base
from app.api.v1.api import api_router

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    openapi_url=f"{settings.API_V1_PREFIX}/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix=settings.API_V1_PREFIX)


@app.on_event("startup")
async def startup_event():
    print(f"SERVER STARTED: {settings.PROJECT_NAME} v{settings.VERSION}")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host=settings.HOST, port=settings.PORT, reload=settings.DEBUG)
"""

# ─── app/core/config.py ───
files["app/core/config.py"] = """
import os
from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    PROJECT_NAME: str = "Plan Parser Backend"
    VERSION: str = "0.1.0"
    DEBUG: bool = True

    HOST: str = "0.0.0.0"
    PORT: int = 8000
    API_V1_PREFIX: str = "/api/v1"
    CORS_ORIGINS: List[str] = ["http://localhost:3000", "http://localhost:5173"]

    DATABASE_URL: str = "sqlite:///./storage/database.db"

    STORAGE_PATH: str = str(Path(__file__).resolve().parent.parent.parent / "storage")
    MAX_UPLOAD_SIZE_MB: int = 50

    PARSING_SERVICE_URL: str = "http://localhost:8001"
    PARSING_TIMEOUT: int = 120

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()
os.makedirs(settings.STORAGE_PATH, exist_ok=True)
"""

# ─── app/core/database.py ───
files["app/core/database.py"] = """
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from app.core.config import settings

engine = create_engine(
    settings.DATABASE_URL,
    connect_args={"check_same_thread": False} if "sqlite" in settings.DATABASE_URL else {},
    echo=settings.DEBUG,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
"""

# ─── app/models/base.py ───
files["app/models/base.py"] = """
import uuid
from sqlalchemy import Column, DateTime
from sqlalchemy.sql import func
from app.core.database import Base


class TimestampMixin:
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)


def generate_uuid() -> str:
    return str(uuid.uuid4())
"""

# ─── app/models/project.py ───
files["app/models/project.py"] = """
from sqlalchemy import Column, String, Text
from sqlalchemy.orm import relationship
from app.models.base import Base, TimestampMixin, generate_uuid


class Project(Base, TimestampMixin):
    __tablename__ = "projects"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    name = Column(String(255), nullable=False, index=True)
    description = Column(Text, nullable=True)
    status = Column(String(50), default="active", nullable=False)

    uploaded_plans = relationship("UploadedPlan", back_populates="project", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Project(id={self.id}, name={self.name})>"
"""

# ─── app/models/uploaded_plan.py ───
files["app/models/uploaded_plan.py"] = """
from sqlalchemy import Column, String, Integer, ForeignKey
from sqlalchemy.orm import relationship
from app.models.base import Base, TimestampMixin, generate_uuid


class UploadedPlan(Base, TimestampMixin):
    __tablename__ = "uploaded_plans"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    original_filename = Column(String(512), nullable=False)
    stored_filename = Column(String(512), nullable=False)
    file_path = Column(String(1024), nullable=False)
    file_size = Column(Integer, nullable=False)
    mime_type = Column(String(128), nullable=True)
    status = Column(String(50), default="uploaded", nullable=False)

    project = relationship("Project", back_populates="uploaded_plans")
    parsed_plans = relationship("ParsedPlan", back_populates="uploaded_plan", cascade="all, delete-orphan")
    processing_jobs = relationship("ProcessingJob", back_populates="uploaded_plan", cascade="all, delete-orphan")
"""

# ─── app/models/parsed_plan.py ───
files["app/models/parsed_plan.py"] = """
from sqlalchemy import Column, String, JSON, Float, ForeignKey
from sqlalchemy.orm import relationship
from app.models.base import Base, TimestampMixin, generate_uuid


class ParsedPlan(Base, TimestampMixin):
    __tablename__ = "parsed_plans"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    uploaded_plan_id = Column(String(36), ForeignKey("uploaded_plans.id", ondelete="CASCADE"), nullable=False)
    plan_type = Column(String(100), nullable=True)
    floor_number = Column(String(20), nullable=True)
    raw_data = Column(JSON, nullable=True)
    rooms = Column(JSON, nullable=True)
    walls = Column(JSON, nullable=True)
    total_area = Column(Float, nullable=True)
    confidence = Column(Float, nullable=True)

    uploaded_plan = relationship("UploadedPlan", back_populates="parsed_plans")
"""

# ─── app/models/processing_job.py ───
files["app/models/processing_job.py"] = """
from sqlalchemy import Column, String, Text, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from app.models.base import Base, TimestampMixin, generate_uuid


class ProcessingJob(Base, TimestampMixin):
    __tablename__ = "processing_jobs"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    uploaded_plan_id = Column(String(36), ForeignKey("uploaded_plans.id", ondelete="CASCADE"), nullable=False)
    status = Column(String(50), default="pending", nullable=False)
    error_message = Column(Text, nullable=True)
    started_at = Column(DateTime(timezone=True), nullable=True)
    finished_at = Column(DateTime(timezone=True), nullable=True)

    uploaded_plan = relationship("UploadedPlan", back_populates="processing_jobs")
"""

# ─── app/schemas/project.py ───
files["app/schemas/project.py"] = """
from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field


class ProjectBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None


class ProjectCreate(ProjectBase):
    pass


class ProjectUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = None
    status: Optional[str] = None


class ProjectResponse(ProjectBase):
    id: str
    status: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ProjectListResponse(BaseModel):
    items: List[ProjectResponse]
    total: int
"""

# ─── app/schemas/upload.py ───
files["app/schemas/upload.py"] = """
from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel


class UploadResponse(BaseModel):
    id: str
    project_id: str
    original_filename: str
    file_size: int
    mime_type: Optional[str]
    status: str
    created_at: datetime

    class Config:
        from_attributes = True


class UploadListResponse(BaseModel):
    items: List[UploadResponse]
    total: int
"""

# ─── app/schemas/parsed_plan.py ───
files["app/schemas/parsed_plan.py"] = """
from datetime import datetime
from typing import Optional, Any, List
from pydantic import BaseModel


class ParsedPlanResponse(BaseModel):
    id: str
    uploaded_plan_id: str
    plan_type: Optional[str]
    floor_number: Optional[str]
    rooms: Optional[Any]
    walls: Optional[Any]
    total_area: Optional[float]
    confidence: Optional[float]
    created_at: datetime

    class Config:
        from_attributes = True


class ParsedPlanListResponse(BaseModel):
    items: List[ParsedPlanResponse]
    total: int
"""

# ─── app/schemas/job.py ───
files["app/schemas/job.py"] = """
from datetime import datetime
from typing import Optional
from pydantic import BaseModel


class JobResponse(BaseModel):
    id: str
    uploaded_plan_id: str
    status: str
    error_message: Optional[str]
    started_at: Optional[datetime]
    finished_at: Optional[datetime]
    created_at: datetime

    class Config:
        from_attributes = True


class JobStartRequest(BaseModel):
    uploaded_plan_id: str
"""

# ─── app/services/storage_service.py ───
files["app/services/storage_service.py"] = """
import os
import uuid
import shutil
from pathlib import Path
from typing import Optional
from fastapi import UploadFile
from app.core.config import settings


class StorageService:
    def __init__(self, base_path: Optional[str] = None):
        self.base_path = Path(base_path or settings.STORAGE_PATH)
        self.base_path.mkdir(parents=True, exist_ok=True)

    def _project_dir(self, project_id: str) -> Path:
        path = self.base_path / "projects" / project_id
        path.mkdir(parents=True, exist_ok=True)
        return path

    async def save_upload(self, project_id: str, file: UploadFile) -> dict:
        ext = Path(file.filename).suffix
        stored_name = f"{uuid.uuid4().hex}{ext}"
        dest_dir = self._project_dir(project_id)
        dest_path = dest_dir / stored_name

        with open(dest_path, "wb") as buffer:
            content = await file.read()
            buffer.write(content)
            file_size = len(content)

        return {
            "original_filename": file.filename,
            "stored_filename": stored_name,
            "file_path": str(dest_path),
            "file_size": file_size,
            "mime_type": file.content_type,
        }

    def delete_file(self, file_path: str) -> bool:
        path = Path(file_path)
        if path.exists():
            path.unlink()
            return True
        return False

    def delete_project_files(self, project_id: str) -> bool:
        dir_path = self.base_path / "projects" / project_id
        if dir_path.exists():
            shutil.rmtree(dir_path)
            return True
        return False


storage_service = StorageService()
"""

# ─── app/services/parsing_service.py ───
files["app/services/parsing_service.py"] = """
from datetime import datetime
from typing import Optional
from sqlalchemy.orm import Session
from app.core.config import settings
from app.models.processing_job import ProcessingJob
from app.models.parsed_plan import ParsedPlan
from app.models.uploaded_plan import UploadedPlan


class ParsingService:
    def __init__(self):
        self.service_url = settings.PARSING_SERVICE_URL
        self.timeout = settings.PARSING_TIMEOUT

    async def start_parsing(self, db: Session, uploaded_plan_id: str) -> ProcessingJob:
        plan = db.query(UploadedPlan).filter(UploadedPlan.id == uploaded_plan_id).first()
        if not plan:
            raise ValueError(f"UploadedPlan {uploaded_plan_id} not found")

        job = ProcessingJob(uploaded_plan_id=uploaded_plan_id, status="pending")
        db.add(job)
        db.commit()
        db.refresh(job)

        await self._process(db, job, plan)
        return job

    async def _process(self, db: Session, job: ProcessingJob, plan: UploadedPlan):
        try:
            job.status = "processing"
            job.started_at = datetime.utcnow()
            db.commit()

            # STUB: fake parsing result
            result = {
                "plan_type": "floor_plan",
                "floor_number": "1",
                "rooms": [
                    {"name": "Kitchen", "area": 12.5},
                    {"name": "Living Room", "area": 28.0},
                    {"name": "Bedroom", "area": 18.3},
                ],
                "walls": [],
                "total_area": 58.8,
                "confidence": 0.87,
            }

            parsed = ParsedPlan(
                uploaded_plan_id=plan.id,
                plan_type=result.get("plan_type"),
                floor_number=result.get("floor_number"),
                rooms=result.get("rooms"),
                walls=result.get("walls"),
                total_area=result.get("total_area"),
                confidence=result.get("confidence"),
                raw_data=result,
            )
            db.add(parsed)

            plan.status = "parsed"
            job.status = "completed"
            job.finished_at = datetime.utcnow()
            db.commit()

        except Exception as e:
            job.status = "failed"
            job.error_message = str(e)
            job.finished_at = datetime.utcnow()
            plan.status = "error"
            db.commit()
            raise

    def get_job_status(self, db: Session, job_id: str) -> Optional[ProcessingJob]:
        return db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()


parsing_service = ParsingService()
"""

# ─── app/api/v1/api.py ───
files["app/api/v1/api.py"] = """
from fastapi import APIRouter
from app.api.v1.routes import health, projects, uploads, parsing, parsed_plan

api_router = APIRouter()

api_router.include_router(health.router, tags=["Health"])
api_router.include_router(projects.router, prefix="/projects", tags=["Projects"])
api_router.include_router(uploads.router, prefix="/uploads", tags=["Uploads"])
api_router.include_router(parsing.router, prefix="/parsing", tags=["Parsing"])
api_router.include_router(parsed_plan.router, prefix="/parsed-plans", tags=["Parsed Plans"])
"""

# ─── app/api/v1/routes/health.py ───
files["app/api/v1/routes/health.py"] = """
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import text
from app.core.config import settings
from app.core.database import get_db

router = APIRouter()


@router.get("/health")
def health_check():
    return {"status": "ok", "service": settings.PROJECT_NAME, "version": settings.VERSION}


@router.get("/health/db")
def health_check_db(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        return {"status": "ok", "database": "connected"}
    except Exception as e:
        return {"status": "error", "database": str(e)}
"""

# ─── app/api/v1/routes/projects.py ───
files["app/api/v1/routes/projects.py"] = """
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models.project import Project
from app.schemas.project import ProjectCreate, ProjectUpdate, ProjectResponse, ProjectListResponse

router = APIRouter()


@router.get("/", response_model=ProjectListResponse)
def list_projects(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    status: Optional[str] = None,
    db: Session = Depends(get_db),
):
    query = db.query(Project)
    if status:
        query = query.filter(Project.status == status)
    total = query.count()
    items = query.order_by(Project.created_at.desc()).offset(skip).limit(limit).all()
    return ProjectListResponse(items=items, total=total)


@router.post("/", response_model=ProjectResponse, status_code=201)
def create_project(data: ProjectCreate, db: Session = Depends(get_db)):
    project = Project(**data.model_dump())
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


@router.get("/{project_id}", response_model=ProjectResponse)
def get_project(project_id: str, db: Session = Depends(get_db)):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


@router.patch("/{project_id}", response_model=ProjectResponse)
def update_project(project_id: str, data: ProjectUpdate, db: Session = Depends(get_db)):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(project, key, value)
    db.commit()
    db.refresh(project)
    return project


@router.delete("/{project_id}", status_code=204)
def delete_project(project_id: str, db: Session = Depends(get_db)):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    db.delete(project)
    db.commit()
"""

# ─── app/api/v1/routes/uploads.py ───
files["app/api/v1/routes/uploads.py"] = """
import os
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Query
from sqlalchemy.orm import Session
from app.core.config import settings
from app.core.database import get_db
from app.models.project import Project
from app.models.uploaded_plan import UploadedPlan
from app.schemas.upload import UploadResponse, UploadListResponse
from app.services.storage_service import storage_service

router = APIRouter()

ALLOWED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".tiff", ".tif", ".dwg", ".dxf"}


@router.post("/", response_model=UploadResponse, status_code=201)
async def upload_file(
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
    db.commit()
    db.refresh(uploaded)
    return uploaded


@router.get("/", response_model=UploadListResponse)
def list_uploads(project_id: str, skip: int = Query(0, ge=0), limit: int = Query(20), db: Session = Depends(get_db)):
    query = db.query(UploadedPlan).filter(UploadedPlan.project_id == project_id)
    total = query.count()
    items = query.order_by(UploadedPlan.created_at.desc()).offset(skip).limit(limit).all()
    return UploadListResponse(items=items, total=total)


@router.get("/{upload_id}", response_model=UploadResponse)
def get_upload(upload_id: str, db: Session = Depends(get_db)):
    upload = db.query(UploadedPlan).filter(UploadedPlan.id == upload_id).first()
    if not upload:
        raise HTTPException(status_code=404, detail="Upload not found")
    return upload


@router.delete("/{upload_id}", status_code=204)
def delete_upload(upload_id: str, db: Session = Depends(get_db)):
    upload = db.query(UploadedPlan).filter(UploadedPlan.id == upload_id).first()
    if not upload:
        raise HTTPException(status_code=404, detail="Upload not found")
    storage_service.delete_file(upload.file_path)
    db.delete(upload)
    db.commit()
"""

# ─── app/api/v1/routes/parsing.py ───
files["app/api/v1/routes/parsing.py"] = """
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.schemas.job import JobResponse, JobStartRequest
from app.services.parsing_service import parsing_service

router = APIRouter()


@router.post("/start", response_model=JobResponse, status_code=201)
async def start_parsing(data: JobStartRequest, db: Session = Depends(get_db)):
    try:
        job = await parsing_service.start_parsing(db, data.uploaded_plan_id)
        return job
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Parsing failed: {str(e)}")


@router.get("/jobs/{job_id}", response_model=JobResponse)
def get_job_status(job_id: str, db: Session = Depends(get_db)):
    job = parsing_service.get_job_status(db, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job
"""

# ─── app/api/v1/routes/parsed_plan.py ───
files["app/api/v1/routes/parsed_plan.py"] = """
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models.parsed_plan import ParsedPlan
from app.schemas.parsed_plan import ParsedPlanResponse, ParsedPlanListResponse

router = APIRouter()


@router.get("/", response_model=ParsedPlanListResponse)
def list_parsed_plans(
    uploaded_plan_id: str = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    query = db.query(ParsedPlan)
    if uploaded_plan_id:
        query = query.filter(ParsedPlan.uploaded_plan_id == uploaded_plan_id)
    total = query.count()
    items = query.order_by(ParsedPlan.created_at.desc()).offset(skip).limit(limit).all()
    return ParsedPlanListResponse(items=items, total=total)


@router.get("/{plan_id}", response_model=ParsedPlanResponse)
def get_parsed_plan(plan_id: str, db: Session = Depends(get_db)):
    plan = db.query(ParsedPlan).filter(ParsedPlan.id == plan_id).first()
    if not plan:
        raise HTTPException(status_code=404, detail="Parsed plan not found")
    return plan


@router.delete("/{plan_id}", status_code=204)
def delete_parsed_plan(plan_id: str, db: Session = Depends(get_db)):
    plan = db.query(ParsedPlan).filter(ParsedPlan.id == plan_id).first()
    if not plan:
        raise HTTPException(status_code=404, detail="Parsed plan not found")
    db.delete(plan)
    db.commit()
"""

# ─── requirements.txt ───
files["requirements.txt"] = """fastapi==0.115.6
uvicorn[standard]==0.34.0
sqlalchemy==2.0.36
alembic==1.14.1
pydantic-settings==2.7.1
python-dotenv==1.0.1
httpx==0.28.1
python-multipart==0.0.20
"""

# ─── .env.example ───
files[".env.example"] = """PROJECT_NAME=Plan Parser Backend
VERSION=0.1.0
DEBUG=true
HOST=0.0.0.0
PORT=8000
DATABASE_URL=sqlite:///./storage/database.db
MAX_UPLOAD_SIZE_MB=50
PARSING_SERVICE_URL=http://localhost:8001
PARSING_TIMEOUT=120
"""

# ─── Dockerfile ───
files["Dockerfile"] = """FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && pip install --no-cache-dir -r requirements.txt

COPY . .
RUN mkdir -p /app/storage

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
"""

# ─── README.md ───
files["README.md"] = (
    "# Plan Parser Backend\n\n"
    "FastAPI backend for uploading and parsing architectural plans.\n\n"
    "## Quick Start\n\n"
    "```bash\n"
    "cd apps/backend\n"
    "python -m venv venv\n"
    "venv\\Scripts\\activate\n"
    "pip install -r requirements.txt\n"
    "copy .env.example .env\n"
    "uvicorn app.main:app --reload --port 8000\n"
    "```\n\n"
    "## API Docs\n\n"
    "Swagger UI: http://localhost:8000/docs\n\n"
    "## Docker\n\n"
    "```bash\n"
    "docker build -t plan-parser-backend .\n"
    "docker run -p 8000:8000 plan-parser-backend\n"
    "```\n"
)

# ─── storage/.gitkeep ───
files["storage/.gitkeep"] = ""


# ============================================================
# СОЗДАНИЕ
# ============================================================
def create_structure():
    print("=" * 50)
    print("  CREATING PROJECT STRUCTURE")
    print("=" * 50)

    for d in directories:
        full_path = os.path.join(BASE_DIR, d)
        os.makedirs(full_path, exist_ok=True)
        print(f"  [DIR]  {full_path}")

    print()

    for filepath, content in files.items():
        full_path = os.path.join(BASE_DIR, filepath)
        os.makedirs(os.path.dirname(full_path), exist_ok=True)
        with open(full_path, "w", encoding="utf-8") as f:
            f.write(content)
        print(f"  [FILE] {full_path}")

    print()
    print("=" * 50)
    print(f"  DONE! Dirs: {len(directories)}, Files: {len(files)}")
    print("=" * 50)
    print()
    print("  Next steps:")
    print(f"    cd {BASE_DIR}")
    print("    python -m venv venv")
    print("    venv\\Scripts\\activate")
    print("    pip install -r requirements.txt")
    print("    copy .env.example .env")
    print("    uvicorn app.main:app --reload")


if __name__ == "__main__":
    create_structure()