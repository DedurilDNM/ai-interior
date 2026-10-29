import os

BASE_DIR = "."
files = {}

# ============================================================
# 1. МОДЕЛИ — LayoutVariant
# ============================================================

files["apps/backend/app/models/layout_variant.py"] = (
    "from sqlalchemy import Column, String, Integer, JSON, ForeignKey, Boolean\n"
    "from sqlalchemy.orm import relationship\n"
    "from app.models.base import Base, TimestampMixin, generate_uuid\n\n\n"
    "class LayoutVariant(Base, TimestampMixin):\n"
    '    __tablename__ = "layout_variants"\n\n'
    "    id = Column(String(36), primary_key=True, default=generate_uuid)\n"
    '    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)\n'
    "    variant_number = Column(Integer, default=1, nullable=False)\n"
    "    is_selected = Column(Boolean, default=False, nullable=False)\n"
    "    furniture = Column(JSON, nullable=True)  # list of placed furniture items\n"
    "    style_id = Column(String(50), nullable=False)\n\n"
    '    project = relationship("Project", back_populates="layout_variants")\n'
)

# ── Обновляем models/__init__.py ──
files["apps/backend/app/models/__init__.py"] = (
    "from app.models.project import Project\n"
    "from app.models.uploaded_plan import UploadedPlan\n"
    "from app.models.parsed_plan import ParsedPlan\n"
    "from app.models.processing_job import ProcessingJob\n"
    "from app.models.layout_variant import LayoutVariant\n"
)

# ── Обновляем project model — добавляем relationship ──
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
    '    layout_variants = relationship("LayoutVariant", back_populates="project", cascade="all, delete-orphan")\n'
)

# ============================================================
# 2. SCHEMA — Layout
# ============================================================

files["apps/backend/app/schemas/layout.py"] = (
    "from datetime import datetime\n"
    "from typing import Optional, List, Any\n"
    "from pydantic import BaseModel\n\n\n"
    "class FurnitureItem(BaseModel):\n"
    "    id: str\n"
    "    name: str\n"
    "    category: str  # bed, sofa, table, chair, etc\n"
    "    room_id: str\n"
    "    x: float  # position\n"
    "    y: float\n"
    "    width: float\n"
    "    height: float\n"
    "    rotation: float = 0  # degrees\n"
    "    color: str = '#8B5CF6'\n\n\n"
    "class LayoutVariantResponse(BaseModel):\n"
    "    id: str\n"
    "    project_id: str\n"
    "    variant_number: int\n"
    "    is_selected: bool\n"
    "    furniture: Optional[List[Any]] = None\n"
    "    style_id: str\n"
    "    created_at: datetime\n"
    "    updated_at: datetime\n\n"
    "    class Config:\n"
    "        from_attributes = True\n\n\n"
    "class LayoutListResponse(BaseModel):\n"
    "    items: List[LayoutVariantResponse]\n"
    "    total: int\n"
)

# ============================================================
# 3. FURNITURE CATALOG — мебель для каждого типа комнаты
# ============================================================

files["apps/backend/app/services/furniture_catalog.py"] = (
    '\"\"\"Furniture catalog for MVP1 — minimalism style.\"\"\"\n\n'
    "# Each item: (name, category, width_m, height_m, color)\n"
    "# width/height in meters\n\n"
    "FURNITURE_BY_ROOM = {\n"
    '    "living_room": [\n'
    '        ("Sofa", "sofa", 2.2, 0.9, "#7C3AED"),\n'
    '        ("Coffee Table", "table", 1.0, 0.6, "#A78BFA"),\n'
    '        ("TV Stand", "tv_stand", 1.5, 0.4, "#6D28D9"),\n'
    '        ("Bookshelf", "shelf", 0.8, 0.3, "#8B5CF6"),\n'
    "    ],\n"
    '    "bedroom": [\n'
    '        ("Double Bed", "bed", 1.8, 2.0, "#3B82F6"),\n'
    '        ("Nightstand", "nightstand", 0.5, 0.4, "#60A5FA"),\n'
    '        ("Wardrobe", "wardrobe", 1.5, 0.6, "#2563EB"),\n'
    '        ("Dresser", "dresser", 0.8, 0.4, "#93C5FD"),\n'
    "    ],\n"
    '    "kitchen": [\n'
    '        ("Kitchen Counter", "counter", 2.5, 0.6, "#F59E0B"),\n'
    '        ("Dining Table", "table", 1.2, 0.8, "#FBBF24"),\n'
    '        ("Chair", "chair", 0.45, 0.45, "#FCD34D"),\n'
    '        ("Chair", "chair", 0.45, 0.45, "#FCD34D"),\n'
    '        ("Fridge", "fridge", 0.7, 0.7, "#D97706"),\n'
    "    ],\n"
    '    "bathroom": [\n'
    '        ("Bathtub", "bathtub", 1.7, 0.7, "#10B981"),\n'
    '        ("Sink", "sink", 0.6, 0.5, "#34D399"),\n'
    '        ("Toilet", "toilet", 0.4, 0.65, "#6EE7B7"),\n'
    "    ],\n"
    '    "corridor": [\n'
    '        ("Shoe Rack", "rack", 0.8, 0.3, "#6B7280"),\n'
    '        ("Coat Hanger", "hanger", 0.5, 0.3, "#9CA3AF"),\n'
    "    ],\n"
    "}\n\n\n"
    "def get_furniture_for_room(room_type: str):\n"
    '    return FURNITURE_BY_ROOM.get(room_type, [])\n'
)

# ============================================================
# 4. LAYOUT ENGINE — расстановка мебели
# ============================================================

files["apps/backend/app/services/layout_engine.py"] = (
    "import uuid\n"
    "import logging\n"
    "from typing import List, Dict, Any\n"
    "from app.services.furniture_catalog import get_furniture_for_room\n\n"
    "logger = logging.getLogger(__name__)\n\n"
    "# Placement rules\n"
    "WALL_OFFSET = 0.1  # meters from wall\n"
    "MIN_PASSAGE = 0.7  # meters for walking\n\n\n"
    "class LayoutEngine:\n"
    '    \"\"\"Places furniture in rooms based on room type and dimensions.\"\"\"\n\n'
    "    def generate(self, parsed_plan_data: dict, style_id: str = 'minimalism') -> List[Dict]:\n"
    '        \"\"\"Generate furniture layout for all rooms.\"\"\"\n'
    '        rooms = parsed_plan_data.get("rooms", [])\n'
    '        scale = parsed_plan_data.get("scale", {})\n'
    '        ppm = scale.get("pixels_per_meter", 100) if scale else 100\n\n'
    '        logger.info(f"Generating layout for {len(rooms)} rooms, style={style_id}")\n\n'
    "        all_furniture = []\n\n"
    "        for room in rooms:\n"
    '            room_id = room["id"]\n'
    '            room_type = room["type"]\n'
    '            polygon = room["polygon"]\n\n'
    "            # Get room bounding box\n"
    "            xs = [p[0] for p in polygon]\n"
    "            ys = [p[1] for p in polygon]\n"
    "            room_x = min(xs)\n"
    "            room_y = min(ys)\n"
    "            room_w = max(xs) - min(xs)\n"
    "            room_h = max(ys) - min(ys)\n\n"
    "            # Get furniture for this room type\n"
    "            catalog = get_furniture_for_room(room_type)\n"
    "            if not catalog:\n"
    "                continue\n\n"
    '            logger.info(f"  Room {room_id} ({room_type}): {room_w}x{room_h}px, "\n'
    '                        f"{len(catalog)} furniture items")\n\n'
    "            # Place furniture\n"
    "            placed = self._place_in_room(\n"
    "                room_id, room_type, catalog,\n"
    "                room_x, room_y, room_w, room_h, ppm\n"
    "            )\n"
    "            all_furniture.extend(placed)\n\n"
    '        logger.info(f"Total furniture placed: {len(all_furniture)}")\n'
    "        return all_furniture\n\n"
    "    def _place_in_room(self, room_id, room_type, catalog,\n"
    "                       rx, ry, rw, rh, ppm):\n"
    '        \"\"\"Place furniture items inside a room.\"\"\"\n'
    "        placed = []\n"
    "        occupied = []  # list of (x, y, w, h) already placed\n\n"
    "        # Convert room padding from meters to pixels\n"
    "        pad = int(WALL_OFFSET * ppm)\n\n"
    "        # Available area\n"
    "        ax = rx + pad\n"
    "        ay = ry + pad\n"
    "        aw = rw - 2 * pad\n"
    "        ah = rh - 2 * pad\n\n"
    "        if aw < 20 or ah < 20:\n"
    "            return placed\n\n"
    "        for name, category, fw_m, fh_m, color in catalog:\n"
    "            # Convert furniture size from meters to pixels\n"
    "            fw = int(fw_m * ppm)\n"
    "            fh = int(fh_m * ppm)\n\n"
    "            # Skip if furniture is bigger than room\n"
    "            if fw > aw or fh > ah:\n"
    "                # Try rotating 90 degrees\n"
    "                if fh > aw or fw > ah:\n"
    "                    continue  # still too big\n"
    "                fw, fh = fh, fw  # rotate\n\n"
    "            # Find position based on room type and furniture category\n"
    "            pos = self._find_position(\n"
    "                category, room_type, ax, ay, aw, ah, fw, fh, occupied\n"
    "            )\n\n"
    "            if pos is None:\n"
    "                continue\n\n"
    "            fx, fy = pos\n"
    "            furniture_id = f\"{room_id}_{category}_{uuid.uuid4().hex[:6]}\"\n\n"
    "            placed.append({\n"
    '                "id": furniture_id,\n'
    '                "name": name,\n'
    '                "category": category,\n'
    '                "room_id": room_id,\n'
    '                "x": fx,\n'
    '                "y": fy,\n'
    '                "width": fw,\n'
    '                "height": fh,\n'
    '                "rotation": 0,\n'
    '                "color": color,\n'
    "            })\n"
    "            occupied.append((fx, fy, fw, fh))\n\n"
    "        return placed\n\n"
    "    def _find_position(self, category, room_type, ax, ay, aw, ah,\n"
    "                       fw, fh, occupied):\n"
    '        \"\"\"Find a good position for furniture.\"\"\"\n\n'
    "        # Strategy: place along walls based on furniture type\n"
    "        candidates = []\n\n"
    "        # Bed, wardrobe, counter, bathtub → against back wall (top)\n"
    '        if category in ("bed", "wardrobe", "counter", "bathtub", "fridge", "tv_stand"):\n'
    "            candidates = [\n"
    "                (ax, ay),                        # top-left corner\n"
    "                (ax + aw - fw, ay),              # top-right corner\n"
    "                (ax + (aw - fw) // 2, ay),       # top center\n"
    "            ]\n\n"
    "        # Sofa → against bottom wall\n"
    '        elif category == "sofa":\n'
    "            candidates = [\n"
    "                (ax, ay + ah - fh),              # bottom-left\n"
    "                (ax + (aw - fw) // 2, ay + ah - fh),  # bottom center\n"
    "            ]\n\n"
    "        # Table → center of room\n"
    '        elif category in ("table",):\n'
    "            candidates = [\n"
    "                (ax + (aw - fw) // 2, ay + (ah - fh) // 2),  # center\n"
    "            ]\n\n"
    "        # Chair → near table, offset\n"
    '        elif category == "chair":\n'
    "            candidates = [\n"
    "                (ax + (aw - fw) // 2 - fw - 5, ay + (ah - fh) // 2),\n"
    "                (ax + (aw - fw) // 2 + fw + 5, ay + (ah - fh) // 2),\n"
    "                (ax + (aw - fw) // 2, ay + (ah - fh) // 2 + fh + 5),\n"
    "            ]\n\n"
    "        # Nightstand → next to bed\n"
    '        elif category == "nightstand":\n'
    "            candidates = [\n"
    "                (ax, ay + fh),                   # left of bed\n"
    "                (ax + aw - fw, ay + fh),         # right of bed\n"
    "            ]\n\n"
    "        # Sink, toilet → against left or right wall\n"
    '        elif category in ("sink", "toilet"):\n'
    "            candidates = [\n"
    "                (ax, ay + (ah - fh) // 2),       # left wall center\n"
    "                (ax + aw - fw, ay + (ah - fh) // 2),  # right wall center\n"
    "            ]\n\n"
    "        # Default: try all corners and edges\n"
    "        else:\n"
    "            candidates = [\n"
    "                (ax, ay),\n"
    "                (ax + aw - fw, ay),\n"
    "                (ax, ay + ah - fh),\n"
    "                (ax + aw - fw, ay + ah - fh),\n"
    "                (ax + (aw - fw) // 2, ay),\n"
    "            ]\n\n"
    "        # Try each candidate, pick first that doesn't overlap\n"
    "        for cx, cy in candidates:\n"
    "            # Ensure within room\n"
    "            if cx < ax or cy < ay:\n"
    "                continue\n"
    "            if cx + fw > ax + aw or cy + fh > ay + ah:\n"
    "                continue\n\n"
    "            # Check overlap with existing furniture\n"
    "            overlap = False\n"
    "            for ox, oy, ow, oh in occupied:\n"
    "                if (cx < ox + ow and cx + fw > ox and\n"
    "                    cy < oy + oh and cy + fh > oy):\n"
    "                    overlap = True\n"
    "                    break\n\n"
    "            if not overlap:\n"
    "                return (cx, cy)\n\n"
    "        return None\n\n\n"
    "layout_engine = LayoutEngine()\n"
)

# ============================================================
# 5. LAYOUT SERVICE — оркестрация
# ============================================================

files["apps/backend/app/services/layout_service.py"] = (
    "from datetime import datetime\n"
    "from typing import Optional, List\n"
    "from sqlalchemy.orm import Session\n"
    "import logging\n\n"
    "from app.models.project import Project\n"
    "from app.models.parsed_plan import ParsedPlan\n"
    "from app.models.layout_variant import LayoutVariant\n"
    "from app.models.processing_job import ProcessingJob\n"
    "from app.services.layout_engine import layout_engine\n\n"
    "logger = logging.getLogger(__name__)\n\n\n"
    "class LayoutService:\n\n"
    "    async def generate_layouts(self, db: Session, project_id: str) -> List[LayoutVariant]:\n"
    "        project = db.query(Project).filter(Project.id == project_id).first()\n"
    "        if not project:\n"
    '            raise ValueError(f"Project {project_id} not found")\n\n'
    "        # Get confirmed parsed plan\n"
    "        parsed = db.query(ParsedPlan).filter(\n"
    "            ParsedPlan.project_id == project_id\n"
    "        ).order_by(ParsedPlan.version.desc()).first()\n\n"
    "        if not parsed or not parsed.data:\n"
    '            raise ValueError("No parsed plan found")\n\n'
    "        # Create job\n"
    "        job = ProcessingJob(\n"
    "            project_id=project_id,\n"
    '            type="generate_layout",\n'
    '            status="running",\n'
    "            progress=10,\n"
    '            stage="generating",\n'
    "            started_at=datetime.utcnow(),\n"
    "        )\n"
    "        db.add(job)\n"
    '        project.status = "layout_generating"\n'
    "        db.commit()\n\n"
    "        try:\n"
    "            # Generate layout\n"
    "            furniture = layout_engine.generate(parsed.data, project.style_id)\n\n"
    "            job.progress = 80\n"
    '            job.stage = "saving"\n'
    "            db.commit()\n\n"
    "            # Delete old variants\n"
    "            db.query(LayoutVariant).filter(\n"
    "                LayoutVariant.project_id == project_id\n"
    "            ).delete()\n\n"
    "            # Save variant\n"
    "            variant = LayoutVariant(\n"
    "                project_id=project_id,\n"
    "                variant_number=1,\n"
    "                is_selected=True,\n"
    "                furniture=furniture,\n"
    "                style_id=project.style_id,\n"
    "            )\n"
    "            db.add(variant)\n\n"
    '            project.status = "layout_ready"\n'
    '            job.status = "completed"\n'
    "            job.progress = 100\n"
    '            job.stage = "done"\n'
    "            job.finished_at = datetime.utcnow()\n"
    "            db.commit()\n"
    "            db.refresh(variant)\n\n"
    '            logger.info(f"Layout generated: {len(furniture)} items")\n'
    "            return [variant]\n\n"
    "        except Exception as e:\n"
    '            logger.error(f"Layout generation failed: {e}")\n'
    '            job.status = "failed"\n'
    "            job.error_message = str(e)\n"
    '            job.stage = "error"\n'
    "            job.finished_at = datetime.utcnow()\n"
    '            project.status = "failed"\n'
    "            db.commit()\n"
    "            raise\n\n"
    "    def get_layouts(self, db: Session, project_id: str) -> List[LayoutVariant]:\n"
    "        return db.query(LayoutVariant).filter(\n"
    "            LayoutVariant.project_id == project_id\n"
    "        ).order_by(LayoutVariant.variant_number).all()\n\n"
    "    def select_variant(self, db: Session, project_id: str, variant_id: str):\n"
    "        # Deselect all\n"
    "        db.query(LayoutVariant).filter(\n"
    "            LayoutVariant.project_id == project_id\n"
    "        ).update({\"is_selected\": False})\n"
    "        # Select one\n"
    "        variant = db.query(LayoutVariant).filter(\n"
    "            LayoutVariant.id == variant_id\n"
    "        ).first()\n"
    "        if variant:\n"
    "            variant.is_selected = True\n"
    "        db.commit()\n"
    "        return variant\n\n\n"
    "layout_service = LayoutService()\n"
)

# ============================================================
# 6. API ROUTE — layout endpoints
# ============================================================

files["apps/backend/app/api/v1/routes/layout.py"] = (
    "from fastapi import APIRouter, Depends, HTTPException\n"
    "from sqlalchemy.orm import Session\n"
    "from app.core.database import get_db\n"
    "from app.schemas.layout import LayoutVariantResponse, LayoutListResponse\n"
    "from app.services.layout_service import layout_service\n\n"
    "router = APIRouter()\n\n\n"
    '@router.post("/{project_id}/generate-layout", status_code=201)\n'
    "async def generate_layout(project_id: str, db: Session = Depends(get_db)):\n"
    "    try:\n"
    "        variants = await layout_service.generate_layouts(db, project_id)\n"
    '        return {"message": "Layout generated", "variants": len(variants)}\n'
    "    except ValueError as e:\n"
    "        raise HTTPException(status_code=404, detail=str(e))\n"
    "    except Exception as e:\n"
    '        raise HTTPException(status_code=500, detail=f"Layout generation failed: {str(e)}")\n\n\n'
    '@router.get("/{project_id}/layouts", response_model=LayoutListResponse)\n'
    "def get_layouts(project_id: str, db: Session = Depends(get_db)):\n"
    "    variants = layout_service.get_layouts(db, project_id)\n"
    "    return LayoutListResponse(items=variants, total=len(variants))\n\n\n"
    '@router.post("/{project_id}/layouts/{variant_id}/select")\n'
    "def select_layout(project_id: str, variant_id: str, db: Session = Depends(get_db)):\n"
    "    variant = layout_service.select_variant(db, project_id, variant_id)\n"
    "    if not variant:\n"
    '        raise HTTPException(status_code=404, detail="Variant not found")\n'
    '    return {"message": "Variant selected", "id": variant.id}\n'
)

# ── Обновляем api.py — добавляем layout route ──
files["apps/backend/app/api/v1/api.py"] = (
    "from fastapi import APIRouter\n"
    "from app.api.v1.routes import health, projects, uploads, parsing, parsed_plan, layout\n\n"
    "api_router = APIRouter()\n\n"
    'api_router.include_router(health.router, tags=["Health"])\n'
    'api_router.include_router(projects.router, prefix="/projects", tags=["Projects"])\n'
    'api_router.include_router(uploads.router, prefix="/projects", tags=["Uploads"])\n'
    'api_router.include_router(parsing.router, prefix="/projects", tags=["Parsing"])\n'
    'api_router.include_router(parsed_plan.router, prefix="/projects", tags=["Parsed Plan"])\n'
    'api_router.include_router(layout.router, prefix="/projects", tags=["Layout"])\n'
)

# ── main.py — import layout model ──
files["apps/backend/app/main.py"] = (
    "from fastapi import FastAPI\n"
    "from fastapi.middleware.cors import CORSMiddleware\n\n"
    "from app.core.config import settings\n"
    "from app.core.database import engine, Base\n"
    "from app.api.v1.api import api_router\n\n"
    "from app.models import project, uploaded_plan, parsed_plan, processing_job  # noqa\n"
    "from app.models import layout_variant  # noqa\n\n"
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

# ============================================================
# 7. FRONTEND — API client update
# ============================================================

files["apps/frontend/src/lib/api.ts"] = (
    'import axios from "axios";\n\n'
    'const API_URL = "http://localhost:8000/api/v1";\n\n'
    "const api = axios.create({ baseURL: API_URL });\n\n"
    "// Projects\n"
    "export async function getProjects() {\n"
    '  const res = await api.get("/projects/");\n'
    "  return res.data;\n"
    "}\n"
    "export async function getProject(id: string) {\n"
    "  const res = await api.get(`/projects/${id}`);\n"
    "  return res.data;\n"
    "}\n"
    'export async function createProject(name: string, styleId: string = "minimalism") {\n'
    '  const res = await api.post("/projects/", { name, style_id: styleId });\n'
    "  return res.data;\n"
    "}\n"
    "export async function deleteProject(id: string) {\n"
    "  await api.delete(`/projects/${id}`);\n"
    "}\n\n"
    "// Upload\n"
    "export async function uploadPlan(projectId: string, file: File) {\n"
    "  const formData = new FormData();\n"
    '  formData.append("file", file);\n'
    "  const res = await api.post(`/projects/${projectId}/upload-plan`, formData, {\n"
    '    headers: { "Content-Type": "multipart/form-data" },\n'
    "  });\n"
    "  return res.data;\n"
    "}\n"
    "export async function getUploads(projectId: string) {\n"
    "  const res = await api.get(`/projects/${projectId}/uploads`);\n"
    "  return res.data;\n"
    "}\n"
    "export function getUploadFileUrl(projectId: string, uploadId: string) {\n"
    "  return `${API_URL}/projects/${projectId}/uploads/${uploadId}/file`;\n"
    "}\n\n"
    "// Parsing\n"
    "export async function startParsing(projectId: string) {\n"
    "  const res = await api.post(`/projects/${projectId}/parse`);\n"
    "  return res.data;\n"
    "}\n"
    "export async function getParsedPlan(projectId: string) {\n"
    "  const res = await api.get(`/projects/${projectId}/parsed-plan`);\n"
    "  return res.data;\n"
    "}\n"
    "export async function confirmParsedPlan(projectId: string) {\n"
    "  const res = await api.put(`/projects/${projectId}/parsed-plan`, { is_confirmed: true });\n"
    "  return res.data;\n"
    "}\n\n"
    "// Layout\n"
    "export async function generateLayout(projectId: string) {\n"
    "  const res = await api.post(`/projects/${projectId}/generate-layout`);\n"
    "  return res.data;\n"
    "}\n"
    "export async function getLayouts(projectId: string) {\n"
    "  const res = await api.get(`/projects/${projectId}/layouts`);\n"
    "  return res.data;\n"
    "}\n\n"
    "export default api;\n"
)

# ============================================================
# 8. FRONTEND — Layout page
# ============================================================

files["apps/frontend/src/app/projects/[id]/layout/page.tsx"] = (
    '"use client";\n\n'
    'import { useEffect, useState } from "react";\n'
    'import { useParams, useRouter } from "next/navigation";\n'
    'import { getParsedPlan, getLayouts } from "@/lib/api";\n\n'
    "export default function LayoutPage() {\n"
    "  const params = useParams();\n"
    "  const router = useRouter();\n"
    "  const projectId = params.id as string;\n\n"
    "  const [parsedPlan, setParsedPlan] = useState<any>(null);\n"
    "  const [layout, setLayout] = useState<any>(null);\n"
    "  const [loading, setLoading] = useState(true);\n\n"
    "  useEffect(() => {\n"
    "    const fetchData = async () => {\n"
    "      try {\n"
    "        const [parsed, layouts] = await Promise.all([\n"
    "          getParsedPlan(projectId),\n"
    "          getLayouts(projectId),\n"
    "        ]);\n"
    "        setParsedPlan(parsed);\n"
    "        if (layouts.items.length > 0) setLayout(layouts.items[0]);\n"
    "      } catch (err) {\n"
    '        console.error("Failed to load", err);\n'
    "      } finally {\n"
    "        setLoading(false);\n"
    "      }\n"
    "    };\n"
    "    fetchData();\n"
    "  }, [projectId]);\n\n"
    '  if (loading) return <p className="text-gray-500 p-8">Loading...</p>;\n'
    '  if (!parsedPlan || !layout) return <p className="text-red-500 p-8">No layout found.</p>;\n\n'
    "  const data = parsedPlan.data;\n"
    "  const furniture = layout.furniture || [];\n\n"
    "  const calcViewBox = () => {\n"
    "    let allX: number[] = [];\n"
    "    let allY: number[] = [];\n"
    "    data.rooms.forEach((r: any) => {\n"
    "      r.polygon.forEach((p: number[]) => { allX.push(p[0]); allY.push(p[1]); });\n"
    "    });\n"
    "    data.walls.forEach((w: any) => {\n"
    "      allX.push(w.start[0], w.end[0]);\n"
    "      allY.push(w.start[1], w.end[1]);\n"
    "    });\n"
    "    furniture.forEach((f: any) => {\n"
    "      allX.push(f.x, f.x + f.width);\n"
    "      allY.push(f.y, f.y + f.height);\n"
    "    });\n"
    '    if (allX.length === 0) return "0 0 1000 850";\n'
    "    const pad = 30;\n"
    "    const minX = Math.min(...allX) - pad;\n"
    "    const minY = Math.min(...allY) - pad;\n"
    "    return `${minX} ${minY} ${Math.max(...allX) - minX + pad * 2} ${Math.max(...allY) - minY + pad * 2}`;\n"
    "  };\n\n"
    '  const roomColors: Record<string, string> = {\n'
    '    living_room: "#DBEAFE", kitchen: "#FEF3C7",\n'
    '    bedroom: "#E0E7FF", bathroom: "#D1FAE5", corridor: "#F3F4F6",\n'
    "  };\n\n"
    "  return (\n"
    "    <div>\n"
    "      <button onClick={() => router.push(`/projects/${projectId}`)}\n"
    '        className="text-sm text-blue-600 hover:underline mb-2">&larr; Back</button>\n'
    '      <h1 className="text-2xl font-bold mb-4">Furniture Layout</h1>\n'
    '      <p className="text-sm text-gray-500 mb-6">{furniture.length} items placed</p>\n\n'
    '      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">\n'
    '        <div className="lg:col-span-2 border rounded-lg p-4 bg-white">\n'
    '          <svg viewBox={calcViewBox()} className="w-full border rounded bg-gray-50"\n'
    '            style={{minHeight: "400px"}}>\n\n'
    "            {/* Walls */}\n"
    "            {data.walls.map((w: any) => (\n"
    '              <line key={w.id} x1={w.start[0]} y1={w.start[1]} x2={w.end[0]} y2={w.end[1]}\n'
    '                stroke="#374151" strokeWidth={w.thickness || 6} strokeLinecap="round" />\n'
    "            ))}\n\n"
    "            {/* Room fills */}\n"
    "            {data.rooms.map((room: any) => {\n"
    '              const pts = room.polygon.map((p: number[]) => `${p[0]},${p[1]}`).join(" ");\n'
    "              return (\n"
    '                <polygon key={room.id} points={pts}\n'
    '                  fill={roomColors[room.type] || "#F0F0F0"}\n'
    '                  fillOpacity="0.3" stroke="none" />\n'
    "              );\n"
    "            })}\n\n"
    "            {/* Furniture */}\n"
    "            {furniture.map((f: any) => (\n"
    '              <g key={f.id}>\n'
    "                <rect x={f.x} y={f.y} width={f.width} height={f.height}\n"
    '                  fill={f.color || "#8B5CF6"} fillOpacity="0.7"\n'
    '                  stroke="#4C1D95" strokeWidth="1" rx="3" />\n'
    "                <text x={f.x + f.width / 2} y={f.y + f.height / 2 + 4}\n"
    '                  textAnchor="middle" fontSize="9" fill="#fff" fontWeight="bold">\n'
    "                  {f.name}\n"
    "                </text>\n"
    "              </g>\n"
    "            ))}\n\n"
    "            {/* Room labels */}\n"
    "            {data.rooms.map((room: any) => {\n"
    "              const xs = room.polygon.map((p: number[]) => p[0]);\n"
    "              const ys = room.polygon.map((p: number[]) => p[1]);\n"
    "              const cx = xs.reduce((a: number, b: number) => a + b, 0) / xs.length;\n"
    "              const cy = ys.reduce((a: number, b: number) => a + b, 0) / ys.length;\n"
    "              return (\n"
    '                <text key={`label_${room.id}`} x={cx} y={cy}\n'
    '                  textAnchor="middle" fontSize="12" fill="#6B7280" fontStyle="italic">\n'
    "                  {room.label}\n"
    "                </text>\n"
    "              );\n"
    "            })}\n"
    "          </svg>\n"
    "        </div>\n\n"
    "        {/* Furniture list */}\n"
    '        <div className="border rounded-lg p-4 bg-white">\n'
    '          <h2 className="font-semibold mb-3">Furniture ({furniture.length})</h2>\n'
    '          <div className="space-y-1 max-h-96 overflow-y-auto">\n'
    "            {furniture.map((f: any) => (\n"
    '              <div key={f.id} className="flex items-center gap-2 bg-gray-50 px-3 py-2 rounded text-sm">\n'
    '                <span className="w-3 h-3 rounded" style={{backgroundColor: f.color}}></span>\n'
    "                <span className=\"font-medium\">{f.name}</span>\n"
    '                <span className="text-gray-400 text-xs ml-auto">{f.room_id}</span>\n'
    "              </div>\n"
    "            ))}\n"
    "          </div>\n"
    "        </div>\n"
    "      </div>\n"
    "    </div>\n"
    "  );\n"
    "}\n"
)

# ============================================================
# 9. PROJECT PAGE — добавляем Step 4
# ============================================================

files["apps/frontend/src/app/projects/[id]/page.tsx"] = (
    '"use client";\n\n'
    'import { useEffect, useState } from "react";\n'
    'import { useParams, useRouter } from "next/navigation";\n'
    'import {\n'
    "  getProject, uploadPlan, startParsing, getParsedPlan,\n"
    "  getUploads, getUploadFileUrl, generateLayout, getLayouts,\n"
    '} from "@/lib/api";\n'
    'import { Project, ParsedPlan, UploadedPlan, STATUS_COLORS } from "@/lib/types";\n\n'
    "export default function ProjectDetailPage() {\n"
    "  const params = useParams();\n"
    "  const router = useRouter();\n"
    "  const projectId = params.id as string;\n\n"
    "  const [project, setProject] = useState<Project | null>(null);\n"
    "  const [parsedPlan, setParsedPlan] = useState<ParsedPlan | null>(null);\n"
    "  const [uploads, setUploads] = useState<UploadedPlan[]>([]);\n"
    "  const [hasLayout, setHasLayout] = useState(false);\n"
    "  const [loading, setLoading] = useState(true);\n"
    "  const [uploading, setUploading] = useState(false);\n"
    "  const [parsing, setParsing] = useState(false);\n"
    "  const [generating, setGenerating] = useState(false);\n"
    '  const [message, setMessage] = useState("");\n\n'
    "  const fetchAll = async () => {\n"
    "    try {\n"
    "      const [proj, uploadsData] = await Promise.all([\n"
    "        getProject(projectId), getUploads(projectId),\n"
    "      ]);\n"
    "      setProject(proj);\n"
    "      setUploads(uploadsData.items);\n"
    "      try { const p = await getParsedPlan(projectId); setParsedPlan(p); } catch {}\n"
    "      try { const l = await getLayouts(projectId); setHasLayout(l.items.length > 0); } catch {}\n"
    "    } catch (err) {\n"
    '      console.error("Failed", err);\n'
    "    } finally { setLoading(false); }\n"
    "  };\n\n"
    "  useEffect(() => { fetchAll(); }, [projectId]);\n\n"
    "  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {\n"
    "    const file = e.target.files?.[0];\n"
    "    if (!file) return;\n"
    '    setUploading(true); setMessage("");\n'
    "    try {\n"
    '      await uploadPlan(projectId, file); setMessage("Uploaded!"); fetchAll();\n'
    '    } catch { setMessage("Upload failed!"); }\n'
    "    finally { setUploading(false); }\n"
    "  };\n\n"
    "  const handleParse = async () => {\n"
    '    setParsing(true); setMessage("");\n'
    "    try {\n"
    '      await startParsing(projectId); setMessage("Parsed!"); fetchAll();\n'
    '    } catch { setMessage("Parse failed!"); }\n'
    "    finally { setParsing(false); }\n"
    "  };\n\n"
    "  const handleGenerateLayout = async () => {\n"
    '    setGenerating(true); setMessage("");\n'
    "    try {\n"
    '      await generateLayout(projectId); setMessage("Layout generated!"); fetchAll();\n'
    '    } catch { setMessage("Layout generation failed!"); }\n'
    "    finally { setGenerating(false); }\n"
    "  };\n\n"
    '  if (loading) return <p className="text-gray-500">Loading...</p>;\n'
    '  if (!project) return <p className="text-red-500">Not found</p>;\n\n'
    "  const latestUpload = uploads[0] || null;\n"
    "  const canParse = !!latestUpload;\n"
    "  const canConfirm = !!parsedPlan;\n"
    "  const canLayout = parsedPlan?.is_confirmed || false;\n\n"
    "  const steps = [\n"
    '    { name: "Upload", done: !!latestUpload },\n'
    '    { name: "Parse", done: !!parsedPlan },\n'
    '    { name: "Confirm", done: parsedPlan?.is_confirmed || false },\n'
    '    { name: "Layout", done: hasLayout },\n'
    '    { name: "3D View", done: false },\n'
    "  ];\n\n"
    "  return (\n"
    "    <div>\n"
    '      <button onClick={() => router.push("/projects")}\n'
    '        className="text-sm text-blue-600 hover:underline mb-1">&larr; Back</button>\n'
    '      <h1 className="text-2xl font-bold">{project.name}</h1>\n'
    '      <div className="flex items-center gap-3 mt-2 mb-6">\n'
    "        <span className={`px-2 py-1 rounded text-xs font-medium ${\n"
    '          STATUS_COLORS[project.status] || "bg-gray-200"}`}>{project.status}</span>\n'
    '        <span className="text-sm text-gray-500">{project.style_id}</span>\n'
    "      </div>\n\n"
    "      {message && <div className=\"mb-4 p-3 bg-blue-50 text-blue-800 rounded-lg\">{message}</div>}\n\n"
    "      {/* Progress */}\n"
    '      <div className="flex items-center gap-1 mb-8 flex-wrap">\n'
    "        {steps.map((step, i) => (\n"
    '          <div key={step.name} className="flex items-center gap-1">\n'
    "            <div className={`w-7 h-7 rounded-full flex items-center justify-center text-xs font-bold ${\n"
    '              step.done ? "bg-green-500 text-white" : "bg-gray-200 text-gray-500"}`}>{i+1}</div>\n'
    '            <span className={`text-xs ${step.done ? "text-green-700" : "text-gray-400"}`}>{step.name}</span>\n'
    "            {i < steps.length - 1 && <div className={`w-8 h-0.5 ${\n"
    '              step.done ? "bg-green-500" : "bg-gray-200"}`}/>}\n'
    "          </div>\n"
    "        ))}\n"
    "      </div>\n\n"
    '      <div className="grid gap-4">\n'
    "        {/* Step 1: Upload */}\n"
    '        <div className="border rounded-lg p-5 bg-white">\n'
    '          <h2 className="text-lg font-semibold mb-2">Step 1: Upload Plan</h2>\n'
    "          <input type=\"file\" accept=\".png,.jpg,.jpeg,.pdf\" onChange={handleUpload}\n"
    "            disabled={uploading}\n"
    '            className="block w-full text-sm text-gray-500 file:mr-4 file:py-2 file:px-4 file:rounded-lg file:border-0 file:bg-blue-50 file:text-blue-700" />\n'
    "          {latestUpload && (\n"
    '            <div className="mt-3 p-3 bg-green-50 rounded">\n'
    '              <p className="text-sm text-green-800">Uploaded: {latestUpload.original_filename}</p>\n'
    "              {latestUpload.file_type !== \"pdf\" && (\n"
    '                <img src={getUploadFileUrl(projectId, latestUpload.id)} className="mt-2 max-h-40 rounded border" />\n'
    "              )}\n"
    "            </div>\n"
    "          )}\n"
    "        </div>\n\n"
    "        {/* Step 2: Parse */}\n"
    '        <div className="border rounded-lg p-5 bg-white">\n'
    '          <h2 className="text-lg font-semibold mb-2">Step 2: Parse Plan</h2>\n'
    "          <button onClick={handleParse} disabled={parsing || !canParse}\n"
    '            className="bg-green-600 text-white px-6 py-2 rounded-lg hover:bg-green-700 disabled:opacity-50">\n'
    "            {parsing ? \"Parsing...\" : \"Parse Plan\"}</button>\n"
    "          {parsedPlan?.data && (\n"
    '            <div className="mt-3 grid grid-cols-4 gap-2">\n'
    "              {[[\"Rooms\",parsedPlan.data.rooms.length],[\"Walls\",parsedPlan.data.walls.length],\n"
    "                [\"Doors\",parsedPlan.data.doors.length],[\"Windows\",parsedPlan.data.windows.length]\n"
    "              ].map(([l,c]) => (\n"
    '                <div key={l as string} className="bg-gray-50 p-2 rounded text-center">\n'
    '                  <p className="text-xl font-bold">{c}</p><p className="text-xs text-gray-500">{l}</p></div>\n'
    "              ))}\n"
    "            </div>\n"
    "          )}\n"
    "        </div>\n\n"
    "        {/* Step 3: Confirm */}\n"
    '        <div className="border rounded-lg p-5 bg-white">\n'
    '          <h2 className="text-lg font-semibold mb-2">Step 3: Confirm Plan</h2>\n'
    "          <button onClick={() => router.push(`/projects/${projectId}/confirm`)}\n"
    "            disabled={!canConfirm}\n"
    '            className="bg-orange-600 text-white px-6 py-2 rounded-lg hover:bg-orange-700 disabled:opacity-50">\n'
    "            {parsedPlan?.is_confirmed ? \"View Confirmed\" : \"View & Confirm\"}</button>\n"
    "          {parsedPlan?.is_confirmed && <span className=\"ml-3 text-green-600 text-sm\">Confirmed!</span>}\n"
    "        </div>\n\n"
    "        {/* Step 4: Layout */}\n"
    '        <div className={`border rounded-lg p-5 ${canLayout ? "bg-white" : "bg-gray-50 opacity-60"}`}>\n'
    '          <h2 className="text-lg font-semibold mb-2">Step 4: Generate Layout</h2>\n'
    '          <p className="text-sm text-gray-500 mb-3">Auto-place furniture in each room</p>\n'
    "          <div className=\"flex gap-3\">\n"
    "            <button onClick={handleGenerateLayout} disabled={generating || !canLayout}\n"
    '              className="bg-purple-600 text-white px-6 py-2 rounded-lg hover:bg-purple-700 disabled:opacity-50">\n'
    "              {generating ? \"Generating...\" : \"Generate Layout\"}</button>\n"
    "            {hasLayout && (\n"
    "              <button onClick={() => router.push(`/projects/${projectId}/layout`)}\n"
    '                className="border border-purple-600 text-purple-600 px-6 py-2 rounded-lg hover:bg-purple-50">\n'
    "                View Layout</button>\n"
    "            )}\n"
    "          </div>\n"
    "        </div>\n\n"
    "        {/* Step 5: 3D */}\n"
    '        <div className="border rounded-lg p-5 bg-gray-50 opacity-60">\n'
    '          <h2 className="text-lg font-semibold mb-1 text-gray-400">Step 5: View 3D</h2>\n'
    '          <p className="text-sm text-gray-400">Coming soon</p>\n'
    "        </div>\n"
    "      </div>\n"
    "    </div>\n"
    "  );\n"
    "}\n"
)


def create():
    print("=" * 50)
    print("  LAYOUT ENGINE")
    print("=" * 50)
    for fp, content in files.items():
        full = os.path.join(BASE_DIR, fp)
        parent = os.path.dirname(full)
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(full, "w", encoding="utf-8") as f:
            f.write(content)
        print(f"  [OK] {full}")
    print(f"\n  DONE! {len(files)} files")

if __name__ == "__main__":
    create()