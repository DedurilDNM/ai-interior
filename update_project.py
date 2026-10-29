import os

BASE_DIR = "."

files = {}

# ============================================================
# DOCS
# ============================================================

files["docs/mvp1.md"] = (
    "# MVP1 - AI Interior Planner\n\n"
    "## Scope\n\n"
    "MVP1 includes:\n"
    "- Upload plan: PNG / JPG / PDF\n"
    "- Basic auto-recognition: walls, doors, windows, rooms, OCR labels, scale\n"
    "- Confirmation/edit screen\n"
    "- 1 style: minimalism\n"
    "- Room types: kitchen, bedroom, living_room, bathroom, corridor\n"
    "- Basic furniture library\n"
    "- Basic layout engine\n"
    "- 2D preview\n"
    "- 3D scene generation\n"
    "- Web viewer\n\n"
    "## NOT in MVP1\n\n"
    "- Perfect recognition\n"
    "- Photorealistic rendering\n"
    "- VR\n"
    "- Multi-story buildings\n"
    "- Auth / roles\n"
)

files["docs/user-flow.md"] = (
    "# User Flow - MVP1\n\n"
    "1. Create Project (name, style=minimalism)\n"
    "2. Upload Plan (PNG/JPG/PDF)\n"
    "3. Parse Plan (system recognizes walls/doors/windows/rooms)\n"
    "4. Confirm Plan (user verifies overlay)\n"
    "5. Generate Layout (system places furniture)\n"
    "6. Choose Layout (user picks variant)\n"
    "7. Generate Scene (system builds 3D)\n"
    "8. View 3D (user views in browser)\n\n"
    "## Project Statuses\n\n"
    "draft -> uploaded -> parsing -> parsed -> confirmed -> "
    "layout_generating -> layout_ready -> scene_generating -> scene_ready\n"
)

files["docs/data-contracts.md"] = (
    "# Data Contracts - MVP1\n\n"
    "## Project\n"
    "- id, name, style_id, status, created_at, updated_at\n\n"
    "## UploadedPlan\n"
    "- id, project_id, original_filename, file_path, file_type, uploaded_at\n\n"
    "## ParsedPlan\n"
    "- id, project_id, version, is_confirmed, data (rooms/walls/doors/windows/labels/scale)\n\n"
    "## ProcessingJob\n"
    "- id, project_id, type, status, progress, stage, error_message\n"
)

files["docs/architecture.md"] = (
    "# Architecture - MVP1\n\n"
    "## Modules\n\n"
    "- Frontend: Next.js + React + TypeScript\n"
    "- Backend: FastAPI + SQLAlchemy + Pydantic\n"
    "- Database: PostgreSQL\n"
    "- Storage: Local filesystem\n"
    "- Parsing: OpenCV + OCR (later)\n"
    "- Layout Engine: Python rule-based (later)\n"
    "- Scene Builder: procedural (later)\n"
    "- Viewer: Three.js (later)\n"
)

# ============================================================
# ROOT FILES
# ============================================================

files[".gitignore"] = (
    "__pycache__/\n"
    "*.pyc\n"
    ".env\n"
    "venv/\n"
    ".venv/\n"
    "node_modules/\n"
    "*.db\n"
    "storage/projects/\n"
    ".next/\n"
    "dist/\n"
)

files["docker-compose.yml"] = (
    'version: "3.8"\n\n'
    "services:\n"
    "  db:\n"
    "    image: postgres:16-alpine\n"
    "    container_name: planner_db\n"
    "    restart: unless-stopped\n"
    "    environment:\n"
    "      POSTGRES_USER: planner\n"
    "      POSTGRES_PASSWORD: planner_secret\n"
    "      POSTGRES_DB: planner_db\n"
    "    ports:\n"
    '      - "5432:5432"\n'
    "    volumes:\n"
    "      - pgdata:/var/lib/postgresql/data\n\n"
    "volumes:\n"
    "  pgdata:\n"
)

files["assets/.gitkeep"] = ""
files["scripts/.gitkeep"] = ""

# ============================================================
# BACKEND
# ============================================================

files["apps/backend/requirements.txt"] = (
    "fastapi==0.115.6\n"
    "uvicorn[standard]==0.34.0\n"
    "sqlalchemy==2.0.36\n"
    "alembic==1.14.1\n"
    "pydantic-settings==2.7.1\n"
    "python-dotenv==1.0.1\n"
    "httpx==0.28.1\n"
    "python-multipart==0.0.20\n"
    "psycopg2-binary==2.9.9\n"
)

files["apps/backend/.env"] = (
    "PROJECT_NAME=AI Interior Planner\n"
    "VERSION=0.1.0\n"
    "DEBUG=true\n"
    "HOST=0.0.0.0\n"
    "PORT=8000\n"
    "DATABASE_URL=postgresql://planner:planner_secret@localhost:5432/planner_db\n"
    "MAX_UPLOAD_SIZE_MB=50\n"
    'CORS_ORIGINS=["http://localhost:3000","http://localhost:5173"]\n'
)

files["apps/backend/.env.example"] = (
    "PROJECT_NAME=AI Interior Planner\n"
    "VERSION=0.1.0\n"
    "DEBUG=true\n"
    "HOST=0.0.0.0\n"
    "PORT=8000\n"
    "DATABASE_URL=postgresql://planner:planner_secret@localhost:5432/planner_db\n"
    "MAX_UPLOAD_SIZE_MB=50\n"
    'CORS_ORIGINS=["http://localhost:3000","http://localhost:5173"]\n'
)

# ─── app/__init__.py ───
files["apps/backend/app/__init__.py"] = ""
files["apps/backend/app/api/__init__.py"] = ""
files["apps/backend/app/api/v1/__init__.py"] = ""
files["apps/backend/app/api/v1/routes/__init__.py"] = ""
files["apps/backend/app/core/__init__.py"] = ""
files["apps/backend/app/schemas/__init__.py"] = ""
files["apps/backend/app/services/__init__.py"] = ""

# ─── app/main.py ───
files["apps/backend/app/main.py"] = (
    "from fastapi import FastAPI\n"
    "from fastapi.middleware.cors import CORSMiddleware\n\n"
    "from app.core.config import settings\n"
    "from app.core.database import engine, Base\n"
    "from app.api.v1.api import api_router\n\n"
    "# Import all models so they register with Base\n"
    "from app.models import project, uploaded_plan, parsed_plan, processing_job  # noqa\n\n"
    "Base.metadata.create_all(bind=engine)\n\n"
    "app = FastAPI(\n"
    "    title=settings.PROJECT_NAME,\n"
    "    version=settings.VERSION,\n"
    '    docs_url="/docs",\n'
    ")\n\n"
    "app.add_middleware(\n"
    "    CORSMiddleware,\n"
    "    allow_origins=settings.CORS_ORIGINS,\n"
    "    allow_credentials=True,\n"
    '    allow_methods=["*"],\n'
    '    allow_headers=["*"],\n'
    ")\n\n"
    "app.include_router(api_router, prefix=settings.API_V1_PREFIX)\n\n\n"
    '@app.on_event("startup")\n'
    "async def startup_event():\n"
    '    print(f"SERVER STARTED: {settings.PROJECT_NAME} v{settings.VERSION}")\n'
)

# ─── app/core/config.py ───
files["apps/backend/app/core/config.py"] = (
    "import os\n"
    "from pathlib import Path\n"
    "from typing import List\n"
    "from pydantic_settings import BaseSettings\n\n\n"
    "class Settings(BaseSettings):\n"
    '    PROJECT_NAME: str = "AI Interior Planner"\n'
    '    VERSION: str = "0.1.0"\n'
    "    DEBUG: bool = True\n\n"
    '    HOST: str = "0.0.0.0"\n'
    "    PORT: int = 8000\n"
    '    API_V1_PREFIX: str = "/api/v1"\n'
    '    CORS_ORIGINS: List[str] = ["http://localhost:3000", "http://localhost:5173"]\n\n'
    '    DATABASE_URL: str = "postgresql://planner:planner_secret@localhost:5432/planner_db"\n\n'
    "    STORAGE_PATH: str = str(Path(__file__).resolve().parent.parent.parent / \"storage\")\n"
    "    MAX_UPLOAD_SIZE_MB: int = 50\n\n"
    "    class Config:\n"
    '        env_file = ".env"\n'
    '        env_file_encoding = "utf-8"\n\n\n'
    "settings = Settings()\n"
    "os.makedirs(settings.STORAGE_PATH, exist_ok=True)\n"
)

# ─── app/core/database.py ───
files["apps/backend/app/core/database.py"] = (
    "from sqlalchemy import create_engine\n"
    "from sqlalchemy.orm import sessionmaker, declarative_base\n"
    "from app.core.config import settings\n\n"
    "connect_args = {}\n"
    'if "sqlite" in settings.DATABASE_URL:\n'
    '    connect_args = {"check_same_thread": False}\n\n'
    "engine = create_engine(\n"
    "    settings.DATABASE_URL,\n"
    "    connect_args=connect_args,\n"
    "    echo=settings.DEBUG,\n"
    ")\n\n"
    "SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)\n"
    "Base = declarative_base()\n\n\n"
    "def get_db():\n"
    "    db = SessionLocal()\n"
    "    try:\n"
    "        yield db\n"
    "    finally:\n"
    "        db.close()\n"
)

# ─── app/models/__init__.py ───
files["apps/backend/app/models/__init__.py"] = (
    "from app.models.project import Project\n"
    "from app.models.uploaded_plan import UploadedPlan\n"
    "from app.models.parsed_plan import ParsedPlan\n"
    "from app.models.processing_job import ProcessingJob\n"
)

# ─── app/models/base.py ───
files["apps/backend/app/models/base.py"] = (
    "import uuid\n"
    "from sqlalchemy import Column, DateTime\n"
    "from sqlalchemy.sql import func\n"
    "from app.core.database import Base\n\n\n"
    "class TimestampMixin:\n"
    "    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)\n"
    "    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)\n\n\n"
    "def generate_uuid() -> str:\n"
    "    return str(uuid.uuid4())\n"
)

# ─── app/models/project.py ───
files["apps/backend/app/models/project.py"] = (
    "from sqlalchemy import Column, String\n"
    "from sqlalchemy.orm import relationship\n"
    "from app.models.base import Base, TimestampMixin, generate_uuid\n\n\n"
    "class Project(Base, TimestampMixin):\n"
    '    __tablename__ = "projects"\n\n'
    "    id = Column(String(36), primary_key=True, default=generate_uuid)\n"
    "    name = Column(String(255), nullable=False, index=True)\n"
    '    style_id = Column(String(50), default="minimalism", nullable=False)\n'
    '    status = Column(String(50), default="draft", nullable=False)\n\n'
    '    uploaded_plans = relationship("UploadedPlan", back_populates="project", cascade="all, delete-orphan")\n'
    '    parsed_plans = relationship("ParsedPlan", back_populates="project", cascade="all, delete-orphan")\n'
    '    processing_jobs = relationship("ProcessingJob", back_populates="project", cascade="all, delete-orphan")\n'
)

# ─── app/models/uploaded_plan.py ───
files["apps/backend/app/models/uploaded_plan.py"] = (
    "from sqlalchemy import Column, String, Integer, DateTime, ForeignKey\n"
    "from sqlalchemy.orm import relationship\n"
    "from sqlalchemy.sql import func\n"
    "from app.models.base import Base, generate_uuid\n\n\n"
    "class UploadedPlan(Base):\n"
    '    __tablename__ = "uploaded_plans"\n\n'
    "    id = Column(String(36), primary_key=True, default=generate_uuid)\n"
    '    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)\n'
    "    original_filename = Column(String(512), nullable=False)\n"
    "    stored_filename = Column(String(512), nullable=False)\n"
    "    file_path = Column(String(1024), nullable=False)\n"
    "    file_size = Column(Integer, nullable=False)\n"
    "    file_type = Column(String(20), nullable=False)\n"
    "    uploaded_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)\n\n"
    '    project = relationship("Project", back_populates="uploaded_plans")\n'
)

# ─── app/models/parsed_plan.py ───
files["apps/backend/app/models/parsed_plan.py"] = (
    "from sqlalchemy import Column, String, Integer, Boolean, JSON, ForeignKey\n"
    "from sqlalchemy.orm import relationship\n"
    "from app.models.base import Base, TimestampMixin, generate_uuid\n\n\n"
    "class ParsedPlan(Base, TimestampMixin):\n"
    '    __tablename__ = "parsed_plans"\n\n'
    "    id = Column(String(36), primary_key=True, default=generate_uuid)\n"
    '    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)\n'
    "    version = Column(Integer, default=1, nullable=False)\n"
    "    is_confirmed = Column(Boolean, default=False, nullable=False)\n"
    "    data = Column(JSON, nullable=True)\n\n"
    '    project = relationship("Project", back_populates="parsed_plans")\n'
)

# ─── app/models/processing_job.py ───
files["apps/backend/app/models/processing_job.py"] = (
    "from sqlalchemy import Column, String, Integer, Text, DateTime, ForeignKey\n"
    "from sqlalchemy.orm import relationship\n"
    "from app.models.base import Base, TimestampMixin, generate_uuid\n\n\n"
    "class ProcessingJob(Base, TimestampMixin):\n"
    '    __tablename__ = "processing_jobs"\n\n'
    "    id = Column(String(36), primary_key=True, default=generate_uuid)\n"
    '    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)\n'
    "    type = Column(String(50), nullable=False)\n"
    '    status = Column(String(50), default="queued", nullable=False)\n'
    "    progress = Column(Integer, default=0, nullable=False)\n"
    '    stage = Column(String(100), default="created", nullable=False)\n'
    "    error_message = Column(Text, nullable=True)\n"
    "    started_at = Column(DateTime(timezone=True), nullable=True)\n"
    "    finished_at = Column(DateTime(timezone=True), nullable=True)\n\n"
    '    project = relationship("Project", back_populates="processing_jobs")\n'
)

# ─── app/schemas/project.py ───
files["apps/backend/app/schemas/project.py"] = (
    "from datetime import datetime\n"
    "from typing import Optional, List\n"
    "from pydantic import BaseModel, Field\n\n\n"
    "class ProjectCreate(BaseModel):\n"
    '    name: str = Field(..., min_length=1, max_length=255)\n'
    '    style_id: str = Field(default="minimalism")\n\n\n'
    "class ProjectUpdate(BaseModel):\n"
    "    name: Optional[str] = Field(None, min_length=1, max_length=255)\n"
    "    style_id: Optional[str] = None\n"
    "    status: Optional[str] = None\n\n\n"
    "class ProjectResponse(BaseModel):\n"
    "    id: str\n"
    "    name: str\n"
    "    style_id: str\n"
    "    status: str\n"
    "    created_at: datetime\n"
    "    updated_at: datetime\n\n"
    "    class Config:\n"
    "        from_attributes = True\n\n\n"
    "class ProjectListResponse(BaseModel):\n"
    "    items: List[ProjectResponse]\n"
    "    total: int\n"
)

# ─── app/schemas/upload.py ───
files["apps/backend/app/schemas/upload.py"] = (
    "from datetime import datetime\n"
    "from typing import List\n"
    "from pydantic import BaseModel\n\n\n"
    "class UploadResponse(BaseModel):\n"
    "    id: str\n"
    "    project_id: str\n"
    "    original_filename: str\n"
    "    file_path: str\n"
    "    file_type: str\n"
    "    file_size: int\n"
    "    uploaded_at: datetime\n\n"
    "    class Config:\n"
    "        from_attributes = True\n\n\n"
    "class UploadListResponse(BaseModel):\n"
    "    items: List[UploadResponse]\n"
    "    total: int\n"
)

# ─── app/schemas/parsed_plan.py ───
files["apps/backend/app/schemas/parsed_plan.py"] = (
    "from datetime import datetime\n"
    "from typing import Optional, Any, List\n"
    "from pydantic import BaseModel\n\n\n"
    "class ParsedPlanData(BaseModel):\n"
    "    rooms: List[Any] = []\n"
    "    walls: List[Any] = []\n"
    "    doors: List[Any] = []\n"
    "    windows: List[Any] = []\n"
    "    labels: List[Any] = []\n"
    "    scale: Optional[Any] = None\n\n\n"
    "class ParsedPlanResponse(BaseModel):\n"
    "    id: str\n"
    "    project_id: str\n"
    "    version: int\n"
    "    is_confirmed: bool\n"
    "    data: Optional[ParsedPlanData] = None\n"
    "    created_at: datetime\n"
    "    updated_at: datetime\n\n"
    "    class Config:\n"
    "        from_attributes = True\n\n\n"
    "class ParsedPlanUpdate(BaseModel):\n"
    "    data: Optional[ParsedPlanData] = None\n"
    "    is_confirmed: Optional[bool] = None\n"
)

# ─── app/schemas/job.py ───
files["apps/backend/app/schemas/job.py"] = (
    "from datetime import datetime\n"
    "from typing import Optional\n"
    "from pydantic import BaseModel\n\n\n"
    "class JobResponse(BaseModel):\n"
    "    id: str\n"
    "    project_id: str\n"
    "    type: str\n"
    "    status: str\n"
    "    progress: int\n"
    "    stage: str\n"
    "    error_message: Optional[str] = None\n"
    "    started_at: Optional[datetime] = None\n"
    "    finished_at: Optional[datetime] = None\n"
    "    created_at: datetime\n"
    "    updated_at: datetime\n\n"
    "    class Config:\n"
    "        from_attributes = True\n"
)

# ─── app/services/storage_service.py ───
files["apps/backend/app/services/storage_service.py"] = (
    "import uuid\n"
    "import shutil\n"
    "from pathlib import Path\n"
    "from typing import Optional\n"
    "from fastapi import UploadFile\n"
    "from app.core.config import settings\n\n\n"
    "class StorageService:\n"
    "    def __init__(self):\n"
    "        self.base_path = Path(settings.STORAGE_PATH)\n"
    "        self.base_path.mkdir(parents=True, exist_ok=True)\n\n"
    "    def _project_dir(self, project_id: str) -> Path:\n"
    '        path = self.base_path / "projects" / project_id / "original"\n'
    "        path.mkdir(parents=True, exist_ok=True)\n"
    "        return path\n\n"
    "    async def save_upload(self, project_id: str, file: UploadFile) -> dict:\n"
    "        ext = Path(file.filename).suffix.lower()\n"
    "        stored_name = f\"{uuid.uuid4().hex}{ext}\"\n"
    "        dest_dir = self._project_dir(project_id)\n"
    "        dest_path = dest_dir / stored_name\n\n"
    '        with open(dest_path, "wb") as buffer:\n'
    "            content = await file.read()\n"
    "            buffer.write(content)\n"
    "            file_size = len(content)\n\n"
    '        file_type = ext.lstrip(".")\n\n'
    "        return {\n"
    '            "original_filename": file.filename,\n'
    '            "stored_filename": stored_name,\n'
    '            "file_path": str(dest_path),\n'
    '            "file_size": file_size,\n'
    '            "file_type": file_type,\n'
    "        }\n\n"
    "    def delete_file(self, file_path: str) -> bool:\n"
    "        path = Path(file_path)\n"
    "        if path.exists():\n"
    "            path.unlink()\n"
    "            return True\n"
    "        return False\n\n"
    "    def delete_project_files(self, project_id: str) -> bool:\n"
    '        dir_path = self.base_path / "projects" / project_id\n'
    "        if dir_path.exists():\n"
    "            shutil.rmtree(dir_path)\n"
    "            return True\n"
    "        return False\n\n\n"
    "storage_service = StorageService()\n"
)

# ─── app/services/parsing_service.py ───
files["apps/backend/app/services/parsing_service.py"] = (
    "from datetime import datetime\n"
    "from typing import Optional\n"
    "from sqlalchemy.orm import Session\n"
    "from app.models.processing_job import ProcessingJob\n"
    "from app.models.parsed_plan import ParsedPlan\n"
    "from app.models.project import Project\n\n\n"
    "class ParsingService:\n\n"
    "    async def start_parsing(self, db: Session, project_id: str) -> ProcessingJob:\n"
    "        project = db.query(Project).filter(Project.id == project_id).first()\n"
    "        if not project:\n"
    '            raise ValueError(f"Project {project_id} not found")\n\n'
    "        job = ProcessingJob(\n"
    "            project_id=project_id,\n"
    '            type="parse_plan",\n'
    '            status="queued",\n'
    "            progress=0,\n"
    '            stage="created",\n'
    "        )\n"
    "        db.add(job)\n"
    "        db.commit()\n"
    "        db.refresh(job)\n\n"
    "        await self._process(db, job, project)\n"
    "        return job\n\n"
    "    async def _process(self, db: Session, job: ProcessingJob, project: Project):\n"
    "        try:\n"
    '            job.status = "running"\n'
    '            job.stage = "preprocessing"\n'
    "            job.progress = 10\n"
    "            job.started_at = datetime.utcnow()\n"
    "            db.commit()\n\n"
    '            job.stage = "detecting_walls"\n'
    "            job.progress = 30\n"
    "            db.commit()\n\n"
    '            job.stage = "detecting_rooms"\n'
    "            job.progress = 50\n"
    "            db.commit()\n\n"
    '            job.stage = "detecting_doors_windows"\n'
    "            job.progress = 70\n"
    "            db.commit()\n\n"
    '            job.stage = "ocr"\n'
    "            job.progress = 85\n"
    "            db.commit()\n\n"
    "            # MOCK RESULT\n"
    "            mock_data = {\n"
    '                "rooms": [\n'
    '                    {"id": "room_1", "type": "living_room", "label": "Living Room",\n'
    '                     "polygon": [[0,0],[600,0],[600,400],[0,400]], "area_sqm": 24.0},\n'
    '                    {"id": "room_2", "type": "kitchen", "label": "Kitchen",\n'
    '                     "polygon": [[600,0],[900,0],[900,400],[600,400]], "area_sqm": 12.0},\n'
    '                    {"id": "room_3", "type": "bedroom", "label": "Bedroom",\n'
    '                     "polygon": [[0,400],[450,400],[450,750],[0,750]], "area_sqm": 15.75},\n'
    '                    {"id": "room_4", "type": "bathroom", "label": "Bathroom",\n'
    '                     "polygon": [[450,400],[700,400],[700,600],[450,600]], "area_sqm": 5.0},\n'
    '                    {"id": "room_5", "type": "corridor", "label": "Corridor",\n'
    '                     "polygon": [[450,600],[700,600],[700,750],[450,750]], "area_sqm": 3.75},\n'
    "                ],\n"
    '                "walls": [\n'
    '                    {"id": "wall_1", "start": [0,0], "end": [900,0], "thickness": 20},\n'
    '                    {"id": "wall_2", "start": [900,0], "end": [900,400], "thickness": 20},\n'
    '                    {"id": "wall_3", "start": [0,0], "end": [0,750], "thickness": 20},\n'
    '                    {"id": "wall_4", "start": [0,750], "end": [700,750], "thickness": 20},\n'
    '                    {"id": "wall_5", "start": [700,400], "end": [700,750], "thickness": 20},\n'
    '                    {"id": "wall_6", "start": [600,0], "end": [600,400], "thickness": 12},\n'
    '                    {"id": "wall_7", "start": [0,400], "end": [700,400], "thickness": 12},\n'
    "                ],\n"
    '                "doors": [\n'
    '                    {"id": "door_1", "position": [300,400], "width": 90},\n'
    '                    {"id": "door_2", "position": [600,200], "width": 80},\n'
    "                ],\n"
    '                "windows": [\n'
    '                    {"id": "win_1", "position": [200,0], "width": 150},\n'
    '                    {"id": "win_2", "position": [750,0], "width": 120},\n'
    "                ],\n"
    '                "labels": [\n'
    '                    {"text": "Living Room", "position": [300,200]},\n'
    '                    {"text": "Kitchen", "position": [750,200]},\n'
    '                    {"text": "Bedroom", "position": [225,575]},\n'
    "                ],\n"
    '                "scale": {"pixels_per_meter": 100, "unit": "m", "estimated": True}\n'
    "            }\n\n"
    "            existing_count = db.query(ParsedPlan).filter(\n"
    "                ParsedPlan.project_id == project.id\n"
    "            ).count()\n\n"
    "            parsed = ParsedPlan(\n"
    "                project_id=project.id,\n"
    "                version=existing_count + 1,\n"
    "                is_confirmed=False,\n"
    "                data=mock_data,\n"
    "            )\n"
    "            db.add(parsed)\n\n"
    '            project.status = "parsed"\n'
    '            job.status = "completed"\n'
    "            job.progress = 100\n"
    '            job.stage = "done"\n'
    "            job.finished_at = datetime.utcnow()\n"
    "            db.commit()\n\n"
    "        except Exception as e:\n"
    '            job.status = "failed"\n'
    "            job.error_message = str(e)\n"
    '            job.stage = "error"\n'
    "            job.finished_at = datetime.utcnow()\n"
    '            project.status = "failed"\n'
    "            db.commit()\n"
    "            raise\n\n"
    "    def get_job(self, db: Session, job_id: str) -> Optional[ProcessingJob]:\n"
    "        return db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()\n\n"
    "    def get_project_jobs(self, db: Session, project_id: str):\n"
    "        return db.query(ProcessingJob).filter(\n"
    "            ProcessingJob.project_id == project_id\n"
    "        ).order_by(ProcessingJob.created_at.desc()).all()\n\n\n"
    "parsing_service = ParsingService()\n"
)

# ─── app/api/v1/api.py ───
files["apps/backend/app/api/v1/api.py"] = (
    "from fastapi import APIRouter\n"
    "from app.api.v1.routes import health, projects, uploads, parsing, parsed_plan\n\n"
    "api_router = APIRouter()\n\n"
    'api_router.include_router(health.router, tags=["Health"])\n'
    'api_router.include_router(projects.router, prefix="/projects", tags=["Projects"])\n'
    'api_router.include_router(uploads.router, prefix="/projects", tags=["Uploads"])\n'
    'api_router.include_router(parsing.router, prefix="/projects", tags=["Parsing"])\n'
    'api_router.include_router(parsed_plan.router, prefix="/projects", tags=["Parsed Plan"])\n'
)

# ─── app/api/v1/routes/health.py ───
files["apps/backend/app/api/v1/routes/health.py"] = (
    "from fastapi import APIRouter, Depends\n"
    "from sqlalchemy.orm import Session\n"
    "from sqlalchemy import text\n"
    "from app.core.config import settings\n"
    "from app.core.database import get_db\n\n"
    "router = APIRouter()\n\n\n"
    '@router.get("/health")\n'
    "def health_check():\n"
    '    return {"status": "ok", "service": settings.PROJECT_NAME, "version": settings.VERSION}\n\n\n'
    '@router.get("/health/db")\n'
    "def health_check_db(db: Session = Depends(get_db)):\n"
    "    try:\n"
    '        db.execute(text("SELECT 1"))\n'
    '        return {"status": "ok", "database": "connected"}\n'
    "    except Exception as e:\n"
    '        return {"status": "error", "database": str(e)}\n'
)

# ─── app/api/v1/routes/projects.py ───
files["apps/backend/app/api/v1/routes/projects.py"] = (
    "from typing import Optional\n"
    "from fastapi import APIRouter, Depends, HTTPException, Query\n"
    "from sqlalchemy.orm import Session\n"
    "from app.core.database import get_db\n"
    "from app.models.project import Project\n"
    "from app.schemas.project import ProjectCreate, ProjectUpdate, ProjectResponse, ProjectListResponse\n\n"
    "router = APIRouter()\n\n\n"
    '@router.get("/", response_model=ProjectListResponse)\n'
    "def list_projects(\n"
    "    skip: int = Query(0, ge=0),\n"
    "    limit: int = Query(20, ge=1, le=100),\n"
    "    status: Optional[str] = None,\n"
    "    db: Session = Depends(get_db),\n"
    "):\n"
    "    query = db.query(Project)\n"
    "    if status:\n"
    "        query = query.filter(Project.status == status)\n"
    "    total = query.count()\n"
    "    items = query.order_by(Project.created_at.desc()).offset(skip).limit(limit).all()\n"
    "    return ProjectListResponse(items=items, total=total)\n\n\n"
    '@router.post("/", response_model=ProjectResponse, status_code=201)\n'
    "def create_project(data: ProjectCreate, db: Session = Depends(get_db)):\n"
    '    project = Project(name=data.name, style_id=data.style_id, status="draft")\n'
    "    db.add(project)\n"
    "    db.commit()\n"
    "    db.refresh(project)\n"
    "    return project\n\n\n"
    '@router.get("/{project_id}", response_model=ProjectResponse)\n'
    "def get_project(project_id: str, db: Session = Depends(get_db)):\n"
    "    project = db.query(Project).filter(Project.id == project_id).first()\n"
    "    if not project:\n"
    '        raise HTTPException(status_code=404, detail="Project not found")\n'
    "    return project\n\n\n"
    '@router.patch("/{project_id}", response_model=ProjectResponse)\n'
    "def update_project(project_id: str, data: ProjectUpdate, db: Session = Depends(get_db)):\n"
    "    project = db.query(Project).filter(Project.id == project_id).first()\n"
    "    if not project:\n"
    '        raise HTTPException(status_code=404, detail="Project not found")\n'
    "    for key, value in data.model_dump(exclude_unset=True).items():\n"
    "        setattr(project, key, value)\n"
    "    db.commit()\n"
    "    db.refresh(project)\n"
    "    return project\n\n\n"
    '@router.delete("/{project_id}", status_code=204)\n'
    "def delete_project(project_id: str, db: Session = Depends(get_db)):\n"
    "    project = db.query(Project).filter(Project.id == project_id).first()\n"
    "    if not project:\n"
    '        raise HTTPException(status_code=404, detail="Project not found")\n'
    "    db.delete(project)\n"
    "    db.commit()\n"
)

# ─── app/api/v1/routes/uploads.py ───
files["apps/backend/app/api/v1/routes/uploads.py"] = (
    "import os\n"
    "from fastapi import APIRouter, Depends, HTTPException, UploadFile, File\n"
    "from sqlalchemy.orm import Session\n"
    "from app.core.config import settings\n"
    "from app.core.database import get_db\n"
    "from app.models.project import Project\n"
    "from app.models.uploaded_plan import UploadedPlan\n"
    "from app.schemas.upload import UploadResponse\n"
    "from app.services.storage_service import storage_service\n\n"
    "router = APIRouter()\n\n"
    'ALLOWED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg"}\n\n\n'
    '@router.post("/{project_id}/upload-plan", response_model=UploadResponse, status_code=201)\n'
    "async def upload_plan(\n"
    "    project_id: str,\n"
    "    file: UploadFile = File(...),\n"
    "    db: Session = Depends(get_db),\n"
    "):\n"
    "    project = db.query(Project).filter(Project.id == project_id).first()\n"
    "    if not project:\n"
    '        raise HTTPException(status_code=404, detail="Project not found")\n\n'
    "    ext = os.path.splitext(file.filename)[1].lower()\n"
    "    if ext not in ALLOWED_EXTENSIONS:\n"
    '        raise HTTPException(status_code=400, detail=f"File type not allowed: {ext}")\n\n'
    "    meta = await storage_service.save_upload(project_id, file)\n\n"
    "    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024\n"
    '    if meta["file_size"] > max_bytes:\n'
    '        storage_service.delete_file(meta["file_path"])\n'
    '        raise HTTPException(status_code=400, detail=f"File too large. Max {settings.MAX_UPLOAD_SIZE_MB} MB")\n\n'
    "    uploaded = UploadedPlan(project_id=project_id, **meta)\n"
    "    db.add(uploaded)\n"
    '    project.status = "uploaded"\n'
    "    db.commit()\n"
    "    db.refresh(uploaded)\n"
    "    return uploaded\n"
)

# ─── app/api/v1/routes/parsing.py ───
files["apps/backend/app/api/v1/routes/parsing.py"] = (
    "from fastapi import APIRouter, Depends, HTTPException\n"
    "from sqlalchemy.orm import Session\n"
    "from app.core.database import get_db\n"
    "from app.schemas.job import JobResponse\n"
    "from app.services.parsing_service import parsing_service\n\n"
    "router = APIRouter()\n\n\n"
    '@router.post("/{project_id}/parse", response_model=JobResponse, status_code=201)\n'
    "async def parse_plan(project_id: str, db: Session = Depends(get_db)):\n"
    "    try:\n"
    "        job = await parsing_service.start_parsing(db, project_id)\n"
    "        return job\n"
    "    except ValueError as e:\n"
    "        raise HTTPException(status_code=404, detail=str(e))\n"
    "    except Exception as e:\n"
    '        raise HTTPException(status_code=500, detail=f"Parsing failed: {str(e)}")\n\n\n'
    '@router.get("/{project_id}/jobs", response_model=list[JobResponse])\n'
    "def get_project_jobs(project_id: str, db: Session = Depends(get_db)):\n"
    "    jobs = parsing_service.get_project_jobs(db, project_id)\n"
    "    return jobs\n"
)

# ─── app/api/v1/routes/parsed_plan.py ───
files["apps/backend/app/api/v1/routes/parsed_plan.py"] = (
    "from fastapi import APIRouter, Depends, HTTPException\n"
    "from sqlalchemy.orm import Session\n"
    "from app.core.database import get_db\n"
    "from app.models.parsed_plan import ParsedPlan\n"
    "from app.models.project import Project\n"
    "from app.schemas.parsed_plan import ParsedPlanResponse, ParsedPlanUpdate\n\n"
    "router = APIRouter()\n\n\n"
    '@router.get("/{project_id}/parsed-plan", response_model=ParsedPlanResponse)\n'
    "def get_parsed_plan(project_id: str, db: Session = Depends(get_db)):\n"
    "    parsed = db.query(ParsedPlan).filter(\n"
    "        ParsedPlan.project_id == project_id\n"
    "    ).order_by(ParsedPlan.version.desc()).first()\n"
    "    if not parsed:\n"
    '        raise HTTPException(status_code=404, detail="No parsed plan found")\n'
    "    return parsed\n\n\n"
    '@router.put("/{project_id}/parsed-plan", response_model=ParsedPlanResponse)\n'
    "def update_parsed_plan(project_id: str, data: ParsedPlanUpdate, db: Session = Depends(get_db)):\n"
    "    parsed = db.query(ParsedPlan).filter(\n"
    "        ParsedPlan.project_id == project_id\n"
    "    ).order_by(ParsedPlan.version.desc()).first()\n"
    "    if not parsed:\n"
    '        raise HTTPException(status_code=404, detail="No parsed plan found")\n\n'
    "    if data.data is not None:\n"
    "        parsed.data = data.data.model_dump()\n"
    "    if data.is_confirmed is not None:\n"
    "        parsed.is_confirmed = data.is_confirmed\n"
    "        if data.is_confirmed:\n"
    "            project = db.query(Project).filter(Project.id == project_id).first()\n"
    "            if project:\n"
    '                project.status = "confirmed"\n\n'
    "    db.commit()\n"
    "    db.refresh(parsed)\n"
    "    return parsed\n"
)

files["apps/backend/storage/.gitkeep"] = ""


# ============================================================
# CREATE
# ============================================================
def create_structure():
    print("=" * 50)
    print("  UPDATING PROJECT TO MVP1")
    print("=" * 50)

    for filepath, content in files.items():
        full_path = os.path.join(BASE_DIR, filepath)
        parent = os.path.dirname(full_path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(full_path, "w", encoding="utf-8") as f:
            f.write(content)
        print(f"  [OK] {full_path}")

    print()
    print("=" * 50)
    print(f"  DONE! {len(files)} files created/updated")
    print("=" * 50)


if __name__ == "__main__":
    create_structure()