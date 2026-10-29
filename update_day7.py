import os

BASE_DIR = "."
files = {}

# ============================================================
# 1. BACKEND — Добавляем эндпоинт для списка файлов проекта
#    и отдачу файлов (чтобы показать превью на фронте)
# ============================================================

files["apps/backend/app/api/v1/routes/uploads.py"] = (
    "import os\n"
    "from fastapi import APIRouter, Depends, HTTPException, UploadFile, File\n"
    "from fastapi.responses import FileResponse\n"
    "from sqlalchemy.orm import Session\n"
    "from app.core.config import settings\n"
    "from app.core.database import get_db\n"
    "from app.models.project import Project\n"
    "from app.models.uploaded_plan import UploadedPlan\n"
    "from app.schemas.upload import UploadResponse, UploadListResponse\n"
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
    "    return uploaded\n\n\n"
    '@router.get("/{project_id}/uploads", response_model=UploadListResponse)\n'
    "def list_uploads(project_id: str, db: Session = Depends(get_db)):\n"
    "    uploads = db.query(UploadedPlan).filter(\n"
    "        UploadedPlan.project_id == project_id\n"
    "    ).order_by(UploadedPlan.uploaded_at.desc()).all()\n"
    "    return UploadListResponse(items=uploads, total=len(uploads))\n\n\n"
    '@router.get("/{project_id}/uploads/{upload_id}/file")\n'
    "def get_upload_file(project_id: str, upload_id: str, db: Session = Depends(get_db)):\n"
    "    upload = db.query(UploadedPlan).filter(\n"
    "        UploadedPlan.id == upload_id,\n"
    "        UploadedPlan.project_id == project_id,\n"
    "    ).first()\n"
    "    if not upload:\n"
    '        raise HTTPException(status_code=404, detail="Upload not found")\n'
    "    if not os.path.exists(upload.file_path):\n"
    '        raise HTTPException(status_code=404, detail="File not found on disk")\n'
    "    return FileResponse(\n"
    "        upload.file_path,\n"
    "        filename=upload.original_filename,\n"
    '        media_type=f"image/{upload.file_type}" if upload.file_type != "pdf" else "application/pdf",\n'
    "    )\n"
)

# ─── Обновим api.py — добавим uploads маршруты ───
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

# ─── Обновим upload schema — добавим UploadListResponse ───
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

# ============================================================
# 2. FRONTEND — Обновляем API клиент
# ============================================================

files["apps/frontend/src/lib/api.ts"] = (
    'import axios from "axios";\n\n'
    'const API_URL = "http://localhost:8000/api/v1";\n\n'
    'const api = axios.create({\n'
    "  baseURL: API_URL,\n"
    "});\n\n"
    "// ── Projects ──\n\n"
    "export async function getProjects() {\n"
    '  const res = await api.get("/projects/");\n'
    "  return res.data;\n"
    "}\n\n"
    "export async function getProject(id: string) {\n"
    "  const res = await api.get(`/projects/${id}`);\n"
    "  return res.data;\n"
    "}\n\n"
    'export async function createProject(name: string, styleId: string = "minimalism") {\n'
    '  const res = await api.post("/projects/", { name, style_id: styleId });\n'
    "  return res.data;\n"
    "}\n\n"
    "export async function deleteProject(id: string) {\n"
    "  await api.delete(`/projects/${id}`);\n"
    "}\n\n"
    "// ── Upload ──\n\n"
    "export async function uploadPlan(projectId: string, file: File) {\n"
    "  const formData = new FormData();\n"
    '  formData.append("file", file);\n'
    "  const res = await api.post(`/projects/${projectId}/upload-plan`, formData, {\n"
    '    headers: { "Content-Type": "multipart/form-data" },\n'
    "  });\n"
    "  return res.data;\n"
    "}\n\n"
    "export async function getUploads(projectId: string) {\n"
    "  const res = await api.get(`/projects/${projectId}/uploads`);\n"
    "  return res.data;\n"
    "}\n\n"
    "export function getUploadFileUrl(projectId: string, uploadId: string) {\n"
    "  return `${API_URL}/projects/${projectId}/uploads/${uploadId}/file`;\n"
    "}\n\n"
    "// ── Parsing ──\n\n"
    "export async function startParsing(projectId: string) {\n"
    "  const res = await api.post(`/projects/${projectId}/parse`);\n"
    "  return res.data;\n"
    "}\n\n"
    "export async function getParsedPlan(projectId: string) {\n"
    "  const res = await api.get(`/projects/${projectId}/parsed-plan`);\n"
    "  return res.data;\n"
    "}\n\n"
    "export async function confirmParsedPlan(projectId: string) {\n"
    "  const res = await api.put(`/projects/${projectId}/parsed-plan`, {\n"
    "    is_confirmed: true,\n"
    "  });\n"
    "  return res.data;\n"
    "}\n\n"
    "export default api;\n"
)

# ============================================================
# 3. FRONTEND — Обновляем страницу проекта (показываем файлы)
# ============================================================

files["apps/frontend/src/app/projects/[id]/page.tsx"] = (
    '"use client";\n\n'
    'import { useEffect, useState } from "react";\n'
    'import { useParams, useRouter } from "next/navigation";\n'
    'import {\n'
    "  getProject,\n"
    "  uploadPlan,\n"
    "  startParsing,\n"
    "  getParsedPlan,\n"
    "  getUploads,\n"
    "  getUploadFileUrl,\n"
    '} from "@/lib/api";\n'
    'import { Project, ParsedPlan, UploadedPlan, STATUS_COLORS } from "@/lib/types";\n\n'
    "export default function ProjectDetailPage() {\n"
    "  const params = useParams();\n"
    "  const router = useRouter();\n"
    "  const projectId = params.id as string;\n\n"
    "  const [project, setProject] = useState<Project | null>(null);\n"
    "  const [parsedPlan, setParsedPlan] = useState<ParsedPlan | null>(null);\n"
    "  const [uploads, setUploads] = useState<UploadedPlan[]>([]);\n"
    "  const [loading, setLoading] = useState(true);\n"
    "  const [uploading, setUploading] = useState(false);\n"
    "  const [parsing, setParsing] = useState(false);\n"
    '  const [message, setMessage] = useState("");\n\n'
    "  const fetchAll = async () => {\n"
    "    try {\n"
    "      const [proj, uploadsData] = await Promise.all([\n"
    "        getProject(projectId),\n"
    "        getUploads(projectId),\n"
    "      ]);\n"
    "      setProject(proj);\n"
    "      setUploads(uploadsData.items);\n\n"
    "      try {\n"
    "        const parsed = await getParsedPlan(projectId);\n"
    "        setParsedPlan(parsed);\n"
    "      } catch {}\n"
    "    } catch (err) {\n"
    '      console.error("Failed to fetch project", err);\n'
    "    } finally {\n"
    "      setLoading(false);\n"
    "    }\n"
    "  };\n\n"
    "  useEffect(() => {\n"
    "    fetchAll();\n"
    "  }, [projectId]);\n\n"
    "  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {\n"
    "    const file = e.target.files?.[0];\n"
    "    if (!file) return;\n"
    "    setUploading(true);\n"
    '    setMessage("");\n'
    "    try {\n"
    "      await uploadPlan(projectId, file);\n"
    '      setMessage("File uploaded successfully!");\n'
    "      fetchAll();\n"
    "    } catch (err) {\n"
    '      setMessage("Upload failed!");\n'
    "    } finally {\n"
    "      setUploading(false);\n"
    "    }\n"
    "  };\n\n"
    "  const handleParse = async () => {\n"
    "    setParsing(true);\n"
    '    setMessage("");\n'
    "    try {\n"
    "      await startParsing(projectId);\n"
    '      setMessage("Parsing completed!");\n'
    "      fetchAll();\n"
    "    } catch (err) {\n"
    '      setMessage("Parsing failed!");\n'
    "    } finally {\n"
    "      setParsing(false);\n"
    "    }\n"
    "  };\n\n"
    '  if (loading) return <p className="text-gray-500">Loading...</p>;\n'
    '  if (!project) return <p className="text-red-500">Project not found</p>;\n\n'
    "  const latestUpload = uploads.length > 0 ? uploads[0] : null;\n"
    "  const canParse = latestUpload !== null;\n"
    "  const canConfirm = parsedPlan !== null;\n\n"
    "  return (\n"
    "    <div>\n"
    "      {/* Header */}\n"
    '      <div className="flex items-center justify-between mb-6">\n'
    "        <div>\n"
    '          <button onClick={() => router.push("/projects")} className="text-sm text-blue-600 hover:underline mb-1">\n'
    "            &larr; Back to projects\n"
    "          </button>\n"
    '          <h1 className="text-2xl font-bold">{project.name}</h1>\n'
    '          <div className="flex items-center gap-3 mt-2">\n'
    "            <span className={`px-2 py-1 rounded text-xs font-medium ${\n"
    '              STATUS_COLORS[project.status] || "bg-gray-200"\n'
    "            }`}>{project.status}</span>\n"
    '            <span className="text-sm text-gray-500">{project.style_id}</span>\n'
    "          </div>\n"
    "        </div>\n"
    "      </div>\n\n"
    "      {message && (\n"
    '        <div className="mb-4 p-3 bg-blue-50 text-blue-800 rounded-lg">{message}</div>\n'
    "      )}\n\n"
    "      {/* Progress bar */}\n"
    '      <div className="flex items-center gap-2 mb-8">\n'
    "        {[\"upload\", \"parse\", \"confirm\"].map((step, i) => {\n"
    "          const done =\n"
    '            (step === "upload" && latestUpload) ||\n'
    '            (step === "parse" && parsedPlan) ||\n'
    '            (step === "confirm" && parsedPlan?.is_confirmed);\n'
    "          return (\n"
    "            <div key={step} className=\"flex items-center gap-2\">\n"
    "              <div className={`w-8 h-8 rounded-full flex items-center justify-center text-sm font-bold ${\n"
    '                done ? "bg-green-500 text-white" : "bg-gray-200 text-gray-500"\n'
    "              }`}>{i + 1}</div>\n"
    '              <span className={`text-sm ${done ? "text-green-700 font-medium" : "text-gray-400"}`}>\n'
    "                {step.charAt(0).toUpperCase() + step.slice(1)}\n"
    "              </span>\n"
    "              {i < 2 && <div className={`w-12 h-0.5 ${\n"
    '                done ? "bg-green-500" : "bg-gray-200"\n'
    "              }`} />}\n"
    "            </div>\n"
    "          );\n"
    "        })}\n"
    "      </div>\n\n"
    '      <div className="grid gap-4">\n\n'
    "        {/* Step 1: Upload */}\n"
    '        <div className="border rounded-lg p-6 bg-white">\n'
    '          <h2 className="text-lg font-semibold mb-3">Step 1: Upload Plan</h2>\n'
    "          <input\n"
    '            type="file"\n'
    '            accept=".png,.jpg,.jpeg,.pdf"\n'
    "            onChange={handleUpload}\n"
    "            disabled={uploading}\n"
    '            className="block w-full text-sm text-gray-500 file:mr-4 file:py-2 file:px-4 file:rounded-lg file:border-0 file:bg-blue-50 file:text-blue-700 hover:file:bg-blue-100"\n'
    "          />\n"
    "          {uploading && <p className=\"text-sm text-blue-600 mt-2\">Uploading...</p>}\n\n"
    "          {/* Show uploaded file */}\n"
    "          {latestUpload && (\n"
    '            <div className="mt-4 p-3 bg-green-50 rounded-lg">\n'
    '              <p className="text-sm text-green-800 font-medium">\n'
    "                Uploaded: {latestUpload.original_filename}\n"
    "              </p>\n"
    '              <p className="text-xs text-green-600">\n'
    "                Size: {(latestUpload.file_size / 1024).toFixed(1)} KB | Type: {latestUpload.file_type}\n"
    "              </p>\n"
    "              {latestUpload.file_type !== \"pdf\" && (\n"
    '                <img\n'
    "                  src={getUploadFileUrl(projectId, latestUpload.id)}\n"
    '                  alt="Uploaded plan"\n'
    '                  className="mt-3 max-h-64 rounded border"\n'
    "                />\n"
    "              )}\n"
    "            </div>\n"
    "          )}\n"
    "        </div>\n\n"
    "        {/* Step 2: Parse */}\n"
    '        <div className="border rounded-lg p-6 bg-white">\n'
    '          <h2 className="text-lg font-semibold mb-3">Step 2: Parse Plan</h2>\n'
    '          <p className="text-sm text-gray-500 mb-4">Detect walls, rooms, doors, windows</p>\n'
    "          <button\n"
    "            onClick={handleParse}\n"
    "            disabled={parsing || !canParse}\n"
    '            className="bg-green-600 text-white px-6 py-2 rounded-lg hover:bg-green-700 disabled:opacity-50"\n'
    "          >\n"
    '            {parsing ? "Parsing..." : "Parse Plan"}\n'
    "          </button>\n\n"
    "          {parsedPlan && parsedPlan.data && (\n"
    '            <div className="mt-4 grid grid-cols-2 md:grid-cols-4 gap-3">\n'
    "              {[\n"
    '                [\"Rooms\", parsedPlan.data.rooms.length],\n'
    '                [\"Walls\", parsedPlan.data.walls.length],\n'
    '                [\"Doors\", parsedPlan.data.doors.length],\n'
    '                [\"Windows\", parsedPlan.data.windows.length],\n'
    "              ].map(([label, count]) => (\n"
    '                <div key={label as string} className="bg-gray-50 p-3 rounded text-center">\n'
    '                  <p className="text-2xl font-bold">{count}</p>\n'
    '                  <p className="text-xs text-gray-500">{label}</p>\n'
    "                </div>\n"
    "              ))}\n"
    "            </div>\n"
    "          )}\n"
    "        </div>\n\n"
    "        {/* Step 3: Confirm */}\n"
    '        <div className="border rounded-lg p-6 bg-white">\n'
    '          <h2 className="text-lg font-semibold mb-3">Step 3: Confirm Plan</h2>\n'
    "          <button\n"
    "            onClick={() => router.push(`/projects/${projectId}/confirm`)}\n"
    "            disabled={!canConfirm}\n"
    '            className="bg-orange-600 text-white px-6 py-2 rounded-lg hover:bg-orange-700 disabled:opacity-50"\n'
    "          >\n"
    "            {parsedPlan?.is_confirmed ? \"View Confirmed Plan\" : \"View & Confirm Plan\"}\n"
    "          </button>\n"
    "          {parsedPlan?.is_confirmed && (\n"
    '            <span className="ml-3 text-green-600 font-medium text-sm">Confirmed!</span>\n'
    "          )}\n"
    "        </div>\n\n"
    "        {/* Future steps - grayed out */}\n"
    '        <div className="border rounded-lg p-6 bg-gray-50 opacity-60">\n'
    '          <h2 className="text-lg font-semibold mb-1 text-gray-400">Step 4: Generate Layout</h2>\n'
    '          <p className="text-sm text-gray-400">Coming soon — auto furniture placement</p>\n'
    "        </div>\n\n"
    '        <div className="border rounded-lg p-6 bg-gray-50 opacity-60">\n'
    '          <h2 className="text-lg font-semibold mb-1 text-gray-400">Step 5: View 3D</h2>\n'
    '          <p className="text-sm text-gray-400">Coming soon — 3D scene in browser</p>\n'
    "        </div>\n\n"
    "      </div>\n"
    "    </div>\n"
    "  );\n"
    "}\n"
)

# ============================================================
# 4. FRONTEND — Обновляем confirm страницу (добавляем превью)
# ============================================================

files["apps/frontend/src/app/projects/[id]/confirm/page.tsx"] = (
    '"use client";\n\n'
    'import { useEffect, useState } from "react";\n'
    'import { useParams, useRouter } from "next/navigation";\n'
    'import { getParsedPlan, confirmParsedPlan, getUploads, getUploadFileUrl } from "@/lib/api";\n'
    'import { ParsedPlan, UploadedPlan } from "@/lib/types";\n\n'
    "export default function ConfirmPlanPage() {\n"
    "  const params = useParams();\n"
    "  const router = useRouter();\n"
    "  const projectId = params.id as string;\n\n"
    "  const [parsedPlan, setParsedPlan] = useState<ParsedPlan | null>(null);\n"
    "  const [latestUpload, setLatestUpload] = useState<UploadedPlan | null>(null);\n"
    "  const [loading, setLoading] = useState(true);\n"
    "  const [confirming, setConfirming] = useState(false);\n\n"
    "  useEffect(() => {\n"
    "    const fetchData = async () => {\n"
    "      try {\n"
    "        const [parsed, uploadsData] = await Promise.all([\n"
    "          getParsedPlan(projectId),\n"
    "          getUploads(projectId),\n"
    "        ]);\n"
    "        setParsedPlan(parsed);\n"
    "        if (uploadsData.items.length > 0) {\n"
    "          setLatestUpload(uploadsData.items[0]);\n"
    "        }\n"
    "      } catch (err) {\n"
    '        console.error("Failed to load data", err);\n'
    "      } finally {\n"
    "        setLoading(false);\n"
    "      }\n"
    "    };\n"
    "    fetchData();\n"
    "  }, [projectId]);\n\n"
    "  const handleConfirm = async () => {\n"
    "    setConfirming(true);\n"
    "    try {\n"
    "      await confirmParsedPlan(projectId);\n"
    '      alert("Plan confirmed!");\n'
    "      router.push(`/projects/${projectId}`);\n"
    "    } catch (err) {\n"
    '      alert("Failed to confirm");\n'
    "    } finally {\n"
    "      setConfirming(false);\n"
    "    }\n"
    "  };\n\n"
    '  if (loading) return <p className="text-gray-500 p-8">Loading...</p>;\n'
    '  if (!parsedPlan) return <p className="text-red-500 p-8">No parsed plan found. Parse first.</p>;\n\n'
    "  const data = parsedPlan.data;\n\n"
    '  const roomColors: Record<string, string> = {\n'
    '    living_room: "#DBEAFE",\n'
    '    kitchen: "#FEF3C7",\n'
    '    bedroom: "#E0E7FF",\n'
    '    bathroom: "#D1FAE5",\n'
    '    corridor: "#F3F4F6",\n'
    "  };\n\n"
    "  return (\n"
    "    <div>\n"
    "      {/* Header */}\n"
    '      <div className="flex items-center justify-between mb-6">\n'
    "        <div>\n"
    "          <button onClick={() => router.push(`/projects/${projectId}`)}\n"
    '            className="text-sm text-blue-600 hover:underline mb-1">\n'
    "            &larr; Back to project\n"
    "          </button>\n"
    '          <h1 className="text-2xl font-bold">Confirm Parsed Plan</h1>\n'
    '          <p className="text-sm text-gray-500 mt-1">\n'
    "            Version {parsedPlan.version} | {parsedPlan.is_confirmed ? \"Confirmed\" : \"Not confirmed\"}\n"
    "          </p>\n"
    "        </div>\n"
    "        <div className=\"flex gap-3\">\n"
    "          <button onClick={() => router.push(`/projects/${projectId}`)}\n"
    '            className="border px-4 py-2 rounded-lg hover:bg-gray-50">Back</button>\n'
    "          <button onClick={handleConfirm}\n"
    "            disabled={confirming || parsedPlan.is_confirmed}\n"
    '            className="bg-green-600 text-white px-6 py-2 rounded-lg hover:bg-green-700 disabled:opacity-50">\n'
    "            {parsedPlan.is_confirmed ? \"Already Confirmed\" : confirming ? \"Confirming...\" : \"Confirm Plan\"}\n"
    "          </button>\n"
    "        </div>\n"
    "      </div>\n\n"
    "      {data && (\n"
    '        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">\n\n'
    "          {/* Original image */}\n"
    '          <div className="border rounded-lg p-4 bg-white">\n'
    '            <h2 className="font-semibold mb-3">Original Plan</h2>\n'
    "            {latestUpload && latestUpload.file_type !== \"pdf\" ? (\n"
    "              <img\n"
    "                src={getUploadFileUrl(projectId, latestUpload.id)}\n"
    '                alt="Original plan"\n'
    '                className="w-full rounded border"\n'
    "              />\n"
    "            ) : (\n"
    '              <div className="h-48 bg-gray-100 rounded flex items-center justify-center text-gray-400">\n'
    "                {latestUpload ? \"PDF preview not available\" : \"No file uploaded\"}\n"
    "              </div>\n"
    "            )}\n"
    "          </div>\n\n"
    "          {/* Parsed plan SVG */}\n"
    '          <div className="border rounded-lg p-4 bg-white">\n'
    '            <h2 className="font-semibold mb-3">Recognized Plan</h2>\n'
    '            <svg viewBox="0 0 1000 850" className="w-full border rounded bg-gray-50">\n'
    "              {data.rooms.map((room: any) => {\n"
    "                const xs = room.polygon.map((p: number[]) => p[0]);\n"
    "                const ys = room.polygon.map((p: number[]) => p[1]);\n"
    "                const minX = Math.min(...xs);\n"
    "                const minY = Math.min(...ys);\n"
    "                const w = Math.max(...xs) - minX;\n"
    "                const h = Math.max(...ys) - minY;\n"
    "                return (\n"
    '                  <g key={room.id}>\n'
    "                    <rect x={minX + 50} y={minY + 50} width={w} height={h}\n"
    '                      fill={roomColors[room.type] || "#F9FAFB"} stroke="#6B7280" strokeWidth="2" />\n'
    "                    <text x={minX + 50 + w/2} y={minY + 50 + h/2}\n"
    '                      textAnchor="middle" fontSize="13" fill="#374151" fontWeight="bold">\n'
    "                      {room.label}</text>\n"
    "                    <text x={minX + 50 + w/2} y={minY + 50 + h/2 + 16}\n"
    '                      textAnchor="middle" fontSize="11" fill="#6B7280">\n'
    "                      {room.area_sqm} m\\u00B2</text>\n"
    "                  </g>\n"
    "                );\n"
    "              })}\n"
    "              {data.doors.map((d: any) => (\n"
    '                <circle key={d.id} cx={d.position[0]+50} cy={d.position[1]+50} r={8}\n'
    '                  fill="#EF4444" stroke="#fff" strokeWidth="2" />\n'
    "              ))}\n"
    "              {data.windows.map((w: any) => (\n"
    '                <rect key={w.id} x={w.position[0]+50-w.width/2} y={w.position[1]+50-4}\n'
    '                  width={w.width} height={8} fill="#3B82F6" rx="2" />\n'
    "              ))}\n"
    "            </svg>\n"
    '            <div className="flex gap-4 mt-3 text-xs text-gray-500">\n'
    '              <span className="flex items-center gap-1">\n'
    '                <span className="w-3 h-3 rounded-full bg-red-500 inline-block"></span> Doors</span>\n'
    '              <span className="flex items-center gap-1">\n'
    '                <span className="w-3 h-3 rounded bg-blue-500 inline-block"></span> Windows</span>\n'
    "            </div>\n"
    "          </div>\n\n"
    "          {/* Details panel */}\n"
    '          <div className="border rounded-lg p-4 bg-white">\n'
    '            <h2 className="font-semibold mb-3">Details</h2>\n\n'
    "            {/* Summary */}\n"
    '            <div className="grid grid-cols-2 gap-2 mb-4">\n'
    "              {[\n"
    '                [\"Rooms\", data.rooms.length],\n'
    '                [\"Walls\", data.walls.length],\n'
    '                [\"Doors\", data.doors.length],\n'
    '                [\"Windows\", data.windows.length],\n'
    "              ].map(([label, count]) => (\n"
    '                <div key={label as string} className="bg-gray-50 p-2 rounded text-center">\n'
    '                  <p className="text-lg font-bold">{count}</p>\n'
    '                  <p className="text-xs text-gray-500">{label}</p>\n'
    "                </div>\n"
    "              ))}\n"
    "            </div>\n\n"
    "            {/* Rooms list */}\n"
    '            <h3 className="text-sm font-medium text-gray-600 mb-2">Rooms</h3>\n'
    '            <div className="space-y-1 mb-4">\n'
    "              {data.rooms.map((room: any) => (\n"
    '                <div key={room.id} className="flex justify-between bg-gray-50 px-3 py-2 rounded text-sm">\n'
    "                  <div>\n"
    '                    <span className="font-medium">{room.label}</span>\n'
    '                    <span className="text-gray-400 ml-2 text-xs">{room.type}</span>\n'
    "                  </div>\n"
    "                  <span>{room.area_sqm} m\\u00B2</span>\n"
    "                </div>\n"
    "              ))}\n"
    "            </div>\n\n"
    "            {/* Total area */}\n"
    '            <div className="bg-blue-50 px-3 py-2 rounded flex justify-between text-sm font-medium mb-4">\n'
    "              <span>Total Area</span>\n"
    "              <span>{data.rooms.reduce((sum: number, r: any) => sum + r.area_sqm, 0).toFixed(1)} m\\u00B2</span>\n"
    "            </div>\n\n"
    "            {/* Scale */}\n"
    "            {data.scale && (\n"
    "              <div>\n"
    '                <h3 className="text-sm font-medium text-gray-600 mb-1">Scale</h3>\n'
    '                <p className="text-sm text-gray-500">\n'
    "                  {data.scale.pixels_per_meter} px/m\n"
    "                  {data.scale.estimated && \" (estimated)\"}\n"
    "                </p>\n"
    "              </div>\n"
    "            )}\n"
    "          </div>\n\n"
    "        </div>\n"
    "      )}\n"
    "    </div>\n"
    "  );\n"
    "}\n"
)

# ============================================================
# 5. PARSING MODULE — Структура для реального парсинга
# ============================================================

files["apps/backend/app/parsing/__init__.py"] = ""

files["apps/backend/app/parsing/README.md"] = (
    "# Parsing Module\\n\\n"
    "This module handles floor plan recognition.\\n\\n"
    "## Pipeline\\n\\n"
    "1. `preprocessor.py` — image cleanup, binarization\\n"
    "2. `wall_detector.py` — detect walls using line detection\\n"
    "3. `room_detector.py` — detect rooms from wall boundaries\\n"
    "4. `door_window_detector.py` — detect doors and windows\\n"
    "5. `ocr_extractor.py` — extract text labels\\n"
    "6. `scale_estimator.py` — estimate scale from dimensions\\n"
    "7. `pipeline.py` — orchestrate all steps\\n"
)

files["apps/backend/app/parsing/preprocessor.py"] = (
    "\"\"\"Image preprocessing for floor plan parsing.\"\"\"\n\n"
    "from pathlib import Path\n"
    "from typing import Optional\n"
    "import logging\n\n"
    "logger = logging.getLogger(__name__)\n\n\n"
    "class Preprocessor:\n"
    "    \"\"\"\n"
    "    Prepares the uploaded image for parsing:\n"
    "    - Convert PDF to image (if needed)\n"
    "    - Resize to standard resolution\n"
    "    - Convert to grayscale\n"
    "    - Apply thresholding / binarization\n"
    "    - Noise removal\n"
    "    \"\"\"\n\n"
    "    def __init__(self, target_width: int = 2000):\n"
    "        self.target_width = target_width\n\n"
    "    def process(self, file_path: str) -> dict:\n"
    "        \"\"\"\n"
    "        Process image file and return preprocessed data.\n\n"
    "        Returns:\n"
    "            dict with keys:\n"
    "                - 'image': preprocessed image (numpy array when OpenCV added)\n"
    "                - 'original_size': (width, height)\n"
    "                - 'processed_size': (width, height)\n"
    "        \"\"\"\n"
    "        logger.info(f\"Preprocessing: {file_path}\")\n\n"
    "        # TODO: Implement with OpenCV\n"
    "        # import cv2\n"
    "        # img = cv2.imread(file_path)\n"
    "        # gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)\n"
    "        # _, binary = cv2.threshold(gray, 127, 255, cv2.THRESH_BINARY)\n\n"
    "        return {\n"
    '            "image": None,\n'
    '            "original_size": (0, 0),\n'
    '            "processed_size": (0, 0),\n'
    '            "file_path": file_path,\n'
    "        }\n"
)

files["apps/backend/app/parsing/wall_detector.py"] = (
    "\"\"\"Wall detection using line detection algorithms.\"\"\"\n\n"
    "import logging\n"
    "from typing import List\n\n"
    "logger = logging.getLogger(__name__)\n\n\n"
    "class WallDetector:\n"
    "    \"\"\"\n"
    "    Detects walls in floor plan image.\n"
    "    Uses Hough Line Transform or similar approach.\n"
    "    \"\"\"\n\n"
    "    def detect(self, preprocessed: dict) -> List[dict]:\n"
    "        \"\"\"\n"
    "        Detect walls from preprocessed image.\n\n"
    "        Returns:\n"
    "            List of wall dicts: {id, start, end, thickness}\n"
    "        \"\"\"\n"
    "        logger.info(\"Detecting walls...\")\n\n"
    "        # TODO: Implement with OpenCV\n"
    "        # - HoughLinesP for line detection\n"
    "        # - Merge close/parallel lines\n"
    "        # - Filter by length and angle\n\n"
    "        return []\n"
)

files["apps/backend/app/parsing/room_detector.py"] = (
    "\"\"\"Room detection from wall boundaries.\"\"\"\n\n"
    "import logging\n"
    "from typing import List\n\n"
    "logger = logging.getLogger(__name__)\n\n\n"
    "class RoomDetector:\n"
    "    \"\"\"\n"
    "    Detects rooms (enclosed areas) from walls.\n"
    "    Uses contour detection on binary image.\n"
    "    \"\"\"\n\n"
    "    def detect(self, preprocessed: dict, walls: List[dict]) -> List[dict]:\n"
    "        \"\"\"\n"
    "        Detect rooms from image and walls.\n\n"
    "        Returns:\n"
    "            List of room dicts: {id, type, label, polygon, area_sqm}\n"
    "        \"\"\"\n"
    "        logger.info(\"Detecting rooms...\")\n\n"
    "        # TODO: Implement\n"
    "        # - Find contours in binary image\n"
    "        # - Filter by area (min/max)\n"
    "        # - Approximate polygon\n"
    "        # - Classify room type\n\n"
    "        return []\n"
)

files["apps/backend/app/parsing/door_window_detector.py"] = (
    "\"\"\"Door and window detection.\"\"\"\n\n"
    "import logging\n"
    "from typing import List, Tuple\n\n"
    "logger = logging.getLogger(__name__)\n\n\n"
    "class DoorWindowDetector:\n"
    "    \"\"\"\n"
    "    Detects doors and windows in floor plan.\n"
    "    Doors: typically shown as arcs or gaps in walls.\n"
    "    Windows: typically shown as parallel lines on walls.\n"
    "    \"\"\"\n\n"
    "    def detect(self, preprocessed: dict, walls: List[dict]) -> Tuple[List[dict], List[dict]]:\n"
    "        \"\"\"\n"
    "        Returns:\n"
    "            (doors, windows) — each a list of dicts\n"
    "        \"\"\"\n"
    "        logger.info(\"Detecting doors and windows...\")\n\n"
    "        # TODO: Implement\n"
    "        doors = []\n"
    "        windows = []\n"
    "        return doors, windows\n"
)

files["apps/backend/app/parsing/ocr_extractor.py"] = (
    "\"\"\"OCR text extraction from floor plan.\"\"\"\n\n"
    "import logging\n"
    "from typing import List\n\n"
    "logger = logging.getLogger(__name__)\n\n\n"
    "class OCRExtractor:\n"
    "    \"\"\"\n"
    "    Extracts text labels from floor plan image.\n"
    "    Uses PaddleOCR or Tesseract.\n"
    "    \"\"\"\n\n"
    "    def extract(self, preprocessed: dict) -> List[dict]:\n"
    "        \"\"\"\n"
    "        Extract text labels.\n\n"
    "        Returns:\n"
    "            List of label dicts: {text, position, confidence}\n"
    "        \"\"\"\n"
    "        logger.info(\"Extracting text labels (OCR)...\")\n\n"
    "        # TODO: Implement with PaddleOCR or Tesseract\n"
    "        return []\n"
)

files["apps/backend/app/parsing/scale_estimator.py"] = (
    "\"\"\"Scale estimation from dimension annotations.\"\"\"\n\n"
    "import logging\n"
    "from typing import Optional, List\n\n"
    "logger = logging.getLogger(__name__)\n\n\n"
    "class ScaleEstimator:\n"
    "    \"\"\"\n"
    "    Estimates the scale of the floor plan (pixels per meter).\n"
    "    Uses OCR-detected dimension annotations.\n"
    "    \"\"\"\n\n"
    "    def estimate(self, preprocessed: dict, labels: List[dict]) -> Optional[dict]:\n"
    "        \"\"\"\n"
    "        Estimate scale.\n\n"
    "        Returns:\n"
    "            dict: {pixels_per_meter, unit, estimated}\n"
    "            or None if cannot estimate\n"
    "        \"\"\"\n"
    "        logger.info(\"Estimating scale...\")\n\n"
    "        # TODO: Implement\n"
    "        # - Find dimension annotations (e.g. \"3.5m\", \"4200mm\")\n"
    "        # - Match to detected lines\n"
    "        # - Calculate ratio\n\n"
    "        return {\n"
    '            "pixels_per_meter": 100,\n'
    '            "unit": "m",\n'
    '            "estimated": True,\n'
    "        }\n"
)

files["apps/backend/app/parsing/pipeline.py"] = (
    "\"\"\"Main parsing pipeline — orchestrates all detection steps.\"\"\"\n\n"
    "import logging\n"
    "from typing import Optional\n\n"
    "from app.parsing.preprocessor import Preprocessor\n"
    "from app.parsing.wall_detector import WallDetector\n"
    "from app.parsing.room_detector import RoomDetector\n"
    "from app.parsing.door_window_detector import DoorWindowDetector\n"
    "from app.parsing.ocr_extractor import OCRExtractor\n"
    "from app.parsing.scale_estimator import ScaleEstimator\n\n"
    "logger = logging.getLogger(__name__)\n\n\n"
    "class ParsingPipeline:\n"
    "    \"\"\"\n"
    "    Full parsing pipeline:\n"
    "    1. Preprocess image\n"
    "    2. Detect walls\n"
    "    3. Detect rooms\n"
    "    4. Detect doors/windows\n"
    "    5. Extract text (OCR)\n"
    "    6. Estimate scale\n"
    "    7. Return ParsedPlan data\n"
    "    \"\"\"\n\n"
    "    def __init__(self):\n"
    "        self.preprocessor = Preprocessor()\n"
    "        self.wall_detector = WallDetector()\n"
    "        self.room_detector = RoomDetector()\n"
    "        self.door_window_detector = DoorWindowDetector()\n"
    "        self.ocr_extractor = OCRExtractor()\n"
    "        self.scale_estimator = ScaleEstimator()\n\n"
    "    def run(self, file_path: str, progress_callback=None) -> dict:\n"
    "        \"\"\"\n"
    "        Run full parsing pipeline.\n\n"
    "        Args:\n"
    "            file_path: path to uploaded plan image\n"
    "            progress_callback: optional callable(stage, progress)\n\n"
    "        Returns:\n"
    "            ParsedPlan data dict\n"
    "        \"\"\"\n"
    "        logger.info(f\"Starting parsing pipeline for: {file_path}\")\n\n"
    "        # Step 1: Preprocess\n"
    "        if progress_callback:\n"
    '            progress_callback("preprocessing", 10)\n'
    "        preprocessed = self.preprocessor.process(file_path)\n\n"
    "        # Step 2: Detect walls\n"
    "        if progress_callback:\n"
    '            progress_callback("detecting_walls", 30)\n'
    "        walls = self.wall_detector.detect(preprocessed)\n\n"
    "        # Step 3: Detect rooms\n"
    "        if progress_callback:\n"
    '            progress_callback("detecting_rooms", 50)\n'
    "        rooms = self.room_detector.detect(preprocessed, walls)\n\n"
    "        # Step 4: Detect doors/windows\n"
    "        if progress_callback:\n"
    '            progress_callback("detecting_doors_windows", 70)\n'
    "        doors, windows = self.door_window_detector.detect(preprocessed, walls)\n\n"
    "        # Step 5: OCR\n"
    "        if progress_callback:\n"
    '            progress_callback("ocr", 85)\n'
    "        labels = self.ocr_extractor.extract(preprocessed)\n\n"
    "        # Step 6: Scale estimation\n"
    "        if progress_callback:\n"
    '            progress_callback("estimating_scale", 95)\n'
    "        scale = self.scale_estimator.estimate(preprocessed, labels)\n\n"
    "        result = {\n"
    '            "rooms": rooms,\n'
    '            "walls": walls,\n'
    '            "doors": doors,\n'
    '            "windows": windows,\n'
    '            "labels": labels,\n'
    '            "scale": scale,\n'
    "        }\n\n"
    "        logger.info(f\"Parsing complete: {len(rooms)} rooms, {len(walls)} walls, \"\n"
    "                    f\"{len(doors)} doors, {len(windows)} windows\")\n\n"
    "        return result\n\n\n"
    "# Singleton\n"
    "parsing_pipeline = ParsingPipeline()\n"
)

# ============================================================
# 6. TEST PLANS — Папка для тестовых чертежей
# ============================================================

files["apps/backend/test_plans/README.md"] = (
    "# Test Floor Plans\\n\\n"
    "Put test floor plan images here (PNG, JPG).\\n\\n"
    "## Recommended test plans:\\n"
    "- Simple 1-room plan\\n"
    "- 2-room apartment\\n"
    "- Standard 3-room apartment\\n"
    "- Plan with clear labels\\n"
    "- Plan with dimensions\\n"
)

files["apps/backend/test_plans/.gitkeep"] = ""

# ============================================================
# CREATE ALL
# ============================================================
def create():
    print("=" * 50)
    print("  DAY 7: STABILIZATION + PARSING MODULE")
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
    print(f"  DONE! {len(files)} files")
    print("=" * 50)


if __name__ == "__main__":
    create()