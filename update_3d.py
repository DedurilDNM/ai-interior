import os

BASE_DIR = "."
files = {}

# ============================================================
# 1. BACKEND — endpoint для данных 3D сцены
# ============================================================

files["apps/backend/app/api/v1/routes/scene.py"] = (
    "from fastapi import APIRouter, Depends, HTTPException\n"
    "from sqlalchemy.orm import Session\n"
    "from app.core.database import get_db\n"
    "from app.models.parsed_plan import ParsedPlan\n"
    "from app.models.layout_variant import LayoutVariant\n\n"
    "router = APIRouter()\n\n\n"
    '@router.get("/{project_id}/scene")\n'
    "def get_scene_data(project_id: str, db: Session = Depends(get_db)):\n"
    "    parsed = db.query(ParsedPlan).filter(\n"
    "        ParsedPlan.project_id == project_id\n"
    "    ).order_by(ParsedPlan.version.desc()).first()\n"
    "    if not parsed or not parsed.data:\n"
    '        raise HTTPException(status_code=404, detail="No parsed plan")\n\n'
    "    layout = db.query(LayoutVariant).filter(\n"
    "        LayoutVariant.project_id == project_id,\n"
    "        LayoutVariant.is_selected == True,\n"
    "    ).first()\n\n"
    "    furniture = layout.furniture if layout else []\n\n"
    "    plan = parsed.data\n"
    '    scale = plan.get("scale", {})\n'
    '    ppm = scale.get("pixels_per_meter", 100) if scale else 100\n\n'
    "    # Convert everything to meters\n"
    "    rooms_3d = []\n"
    '    for room in plan.get("rooms", []):\n'
    '        poly = room["polygon"]\n'
    "        xs = [p[0] / ppm for p in poly]\n"
    "        ys = [p[1] / ppm for p in poly]\n"
    "        rooms_3d.append({\n"
    '            "id": room["id"],\n'
    '            "type": room["type"],\n'
    '            "label": room["label"],\n'
    '            "x": min(xs),\n'
    '            "z": min(ys),\n'
    '            "width": max(xs) - min(xs),\n'
    '            "depth": max(ys) - min(ys),\n'
    "        })\n\n"
    "    walls_3d = []\n"
    '    for wall in plan.get("walls", []):\n'
    "        walls_3d.append({\n"
    '            "id": wall["id"],\n'
    '            "x1": wall["start"][0] / ppm,\n'
    '            "z1": wall["start"][1] / ppm,\n'
    '            "x2": wall["end"][0] / ppm,\n'
    '            "z2": wall["end"][1] / ppm,\n'
    '            "thickness": 0.15,\n'
    '            "height": 2.8,\n'
    "        })\n\n"
    "    furniture_3d = []\n"
    "    for f in furniture:\n"
    "        furniture_3d.append({\n"
    '            "id": f["id"],\n'
    '            "name": f["name"],\n'
    '            "category": f["category"],\n'
    '            "x": f["x"] / ppm,\n'
    '            "z": f["y"] / ppm,\n'
    '            "width": f["width"] / ppm,\n'
    '            "depth": f["height"] / ppm,\n'
    '            "height": _furniture_height(f["category"]),\n'
    '            "color": f.get("color", "#8B5CF6"),\n'
    "        })\n\n"
    "    doors_3d = []\n"
    '    for d in plan.get("doors", []):\n'
    "        doors_3d.append({\n"
    '            "id": d["id"],\n'
    '            "x": d["position"][0] / ppm,\n'
    '            "z": d["position"][1] / ppm,\n'
    '            "width": d.get("width", 80) / ppm,\n'
    "        })\n\n"
    "    windows_3d = []\n"
    '    for w in plan.get("windows", []):\n'
    "        windows_3d.append({\n"
    '            "id": w["id"],\n'
    '            "x": w["position"][0] / ppm,\n'
    '            "z": w["position"][1] / ppm,\n'
    '            "width": w.get("width", 100) / ppm,\n'
    "        })\n\n"
    "    return {\n"
    '        "rooms": rooms_3d,\n'
    '        "walls": walls_3d,\n'
    '        "furniture": furniture_3d,\n'
    '        "doors": doors_3d,\n'
    '        "windows": windows_3d,\n'
    '        "wall_height": 2.8,\n'
    '        "pixels_per_meter": ppm,\n'
    "    }\n\n\n"
    "def _furniture_height(category: str) -> float:\n"
    "    heights = {\n"
    '        "bed": 0.5, "sofa": 0.8, "table": 0.75,\n'
    '        "chair": 0.85, "nightstand": 0.55, "wardrobe": 2.0,\n'
    '        "dresser": 0.8, "counter": 0.9, "fridge": 1.8,\n'
    '        "tv_stand": 0.5, "shelf": 1.8, "bathtub": 0.6,\n'
    '        "sink": 0.85, "toilet": 0.4, "rack": 1.0, "hanger": 1.7,\n'
    "    }\n"
    "    return heights.get(category, 0.7)\n"
)

# ── Update api.py ──
files["apps/backend/app/api/v1/api.py"] = (
    "from fastapi import APIRouter\n"
    "from app.api.v1.routes import health, projects, uploads, parsing, parsed_plan, layout, scene\n\n"
    "api_router = APIRouter()\n\n"
    'api_router.include_router(health.router, tags=["Health"])\n'
    'api_router.include_router(projects.router, prefix="/projects", tags=["Projects"])\n'
    'api_router.include_router(uploads.router, prefix="/projects", tags=["Uploads"])\n'
    'api_router.include_router(parsing.router, prefix="/projects", tags=["Parsing"])\n'
    'api_router.include_router(parsed_plan.router, prefix="/projects", tags=["Parsed Plan"])\n'
    'api_router.include_router(layout.router, prefix="/projects", tags=["Layout"])\n'
    'api_router.include_router(scene.router, prefix="/projects", tags=["3D Scene"])\n'
)

# ============================================================
# 2. FRONTEND — api update
# ============================================================

files["apps/frontend/src/lib/api.ts"] = (
    'import axios from "axios";\n\n'
    'const API_URL = "http://localhost:8000/api/v1";\n'
    "const api = axios.create({ baseURL: API_URL });\n\n"
    "export async function getProjects() { return (await api.get('/projects/')).data; }\n"
    "export async function getProject(id: string) { return (await api.get(`/projects/${id}`)).data; }\n"
    'export async function createProject(name: string, styleId = "minimalism") {\n'
    "  return (await api.post('/projects/', { name, style_id: styleId })).data;\n"
    "}\n"
    "export async function deleteProject(id: string) { await api.delete(`/projects/${id}`); }\n\n"
    "export async function uploadPlan(projectId: string, file: File) {\n"
    '  const fd = new FormData(); fd.append("file", file);\n'
    "  return (await api.post(`/projects/${projectId}/upload-plan`, fd, {\n"
    '    headers: { "Content-Type": "multipart/form-data" },\n'
    "  })).data;\n"
    "}\n"
    "export async function getUploads(projectId: string) {\n"
    "  return (await api.get(`/projects/${projectId}/uploads`)).data;\n"
    "}\n"
    "export function getUploadFileUrl(projectId: string, uploadId: string) {\n"
    "  return `${API_URL}/projects/${projectId}/uploads/${uploadId}/file`;\n"
    "}\n\n"
    "export async function startParsing(projectId: string) {\n"
    "  return (await api.post(`/projects/${projectId}/parse`)).data;\n"
    "}\n"
    "export async function getParsedPlan(projectId: string) {\n"
    "  return (await api.get(`/projects/${projectId}/parsed-plan`)).data;\n"
    "}\n"
    "export async function confirmParsedPlan(projectId: string) {\n"
    "  return (await api.put(`/projects/${projectId}/parsed-plan`, { is_confirmed: true })).data;\n"
    "}\n"
    "export async function saveParsedPlan(projectId: string, data: any, confirm: boolean = false) {\n"
    "  return (await api.put(`/projects/${projectId}/parsed-plan`, { data, is_confirmed: confirm })).data;\n"
    "}\n\n"
    "export async function generateLayout(projectId: string) {\n"
    "  return (await api.post(`/projects/${projectId}/generate-layout`)).data;\n"
    "}\n"
    "export async function getLayouts(projectId: string) {\n"
    "  return (await api.get(`/projects/${projectId}/layouts`)).data;\n"
    "}\n\n"
    "export async function getSceneData(projectId: string) {\n"
    "  return (await api.get(`/projects/${projectId}/scene`)).data;\n"
    "}\n\n"
    "export default api;\n"
)

# ============================================================
# 3. 3D VIEWER — Scene component
# ============================================================

files["apps/frontend/src/components/Scene3D.tsx"] = (
    '"use client";\n\n'
    "import { Canvas } from '@react-three/fiber';\n"
    "import { OrbitControls, PerspectiveCamera, Environment, Text } from '@react-three/drei';\n"
    "import * as THREE from 'three';\n\n"
    "// Room floor colors\n"
    "const ROOM_FLOOR_COLORS: Record<string, string> = {\n"
    '  living_room: "#E8E0F0",\n'
    '  bedroom: "#E0E8F0",\n'
    '  kitchen: "#F0E8D0",\n'
    '  bathroom: "#D8F0E8",\n'
    '  corridor: "#E8E8E8",\n'
    "};\n\n"
    "// Wall component\n"
    "function Wall({ wall }: { wall: any }) {\n"
    "  const dx = wall.x2 - wall.x1;\n"
    "  const dz = wall.z2 - wall.z1;\n"
    "  const length = Math.sqrt(dx * dx + dz * dz);\n"
    "  const angle = Math.atan2(dz, dx);\n"
    "  const cx = (wall.x1 + wall.x2) / 2;\n"
    "  const cz = (wall.z1 + wall.z2) / 2;\n"
    "  const h = wall.height || 2.8;\n"
    "  const t = wall.thickness || 0.15;\n\n"
    "  return (\n"
    "    <mesh\n"
    "      position={[cx, h / 2, cz]}\n"
    "      rotation={[0, -angle, 0]}\n"
    "    >\n"
    "      <boxGeometry args={[length, h, t]} />\n"
    '      <meshStandardMaterial color="#E5E7EB" />\n'
    "    </mesh>\n"
    "  );\n"
    "}\n\n"
    "// Room floor\n"
    "function RoomFloor({ room }: { room: any }) {\n"
    "  const color = ROOM_FLOOR_COLORS[room.type] || '#F0F0F0';\n"
    "  return (\n"
    "    <group>\n"
    "      <mesh\n"
    "        position={[room.x + room.width / 2, 0.01, room.z + room.depth / 2]}\n"
    "        rotation={[-Math.PI / 2, 0, 0]}\n"
    "      >\n"
    "        <planeGeometry args={[room.width, room.depth]} />\n"
    "        <meshStandardMaterial color={color} side={THREE.DoubleSide} />\n"
    "      </mesh>\n"
    "    </group>\n"
    "  );\n"
    "}\n\n"
    "// Furniture item\n"
    "function FurnitureItem({ item }: { item: any }) {\n"
    "  const h = item.height || 0.7;\n"
    "  return (\n"
    "    <group>\n"
    "      <mesh\n"
    "        position={[\n"
    "          item.x + item.width / 2,\n"
    "          h / 2,\n"
    "          item.z + item.depth / 2,\n"
    "        ]}\n"
    "      >\n"
    "        <boxGeometry args={[item.width, h, item.depth]} />\n"
    "        <meshStandardMaterial color={item.color || '#8B5CF6'} />\n"
    "      </mesh>\n"
    "      {/* Label on top */}\n"
    "      <Text\n"
    "        position={[\n"
    "          item.x + item.width / 2,\n"
    "          h + 0.15,\n"
    "          item.z + item.depth / 2,\n"
    "        ]}\n"
    "        fontSize={0.15}\n"
    '        color="#4C1D95"\n'
    "        anchorX=\"center\"\n"
    "        anchorY=\"middle\"\n"
    "        rotation={[-Math.PI / 4, 0, 0]}\n"
    "      >\n"
    "        {item.name}\n"
    "      </Text>\n"
    "    </group>\n"
    "  );\n"
    "}\n\n"
    "// Door marker\n"
    "function Door({ door }: { door: any }) {\n"
    "  return (\n"
    "    <mesh position={[door.x, 1.0, door.z]}>\n"
    "      <boxGeometry args={[door.width, 2.0, 0.05]} />\n"
    '      <meshStandardMaterial color="#92400E" transparent opacity={0.5} />\n'
    "    </mesh>\n"
    "  );\n"
    "}\n\n"
    "// Window marker\n"
    "function WindowMark({ win }: { win: any }) {\n"
    "  return (\n"
    "    <mesh position={[win.x, 1.5, win.z]}>\n"
    "      <boxGeometry args={[win.width, 1.0, 0.05]} />\n"
    '      <meshStandardMaterial color="#93C5FD" transparent opacity={0.6} />\n'
    "    </mesh>\n"
    "  );\n"
    "}\n\n"
    "// Main scene\n"
    "interface SceneData {\n"
    "  rooms: any[];\n"
    "  walls: any[];\n"
    "  furniture: any[];\n"
    "  doors: any[];\n"
    "  windows: any[];\n"
    "}\n\n"
    "function Scene({ data }: { data: SceneData }) {\n"
    "  // Calculate center of the scene\n"
    "  const allX = data.walls.map(w => (w.x1 + w.x2) / 2);\n"
    "  const allZ = data.walls.map(w => (w.z1 + w.z2) / 2);\n"
    "  const centerX = allX.length > 0 ? allX.reduce((a: number, b: number) => a + b, 0) / allX.length : 5;\n"
    "  const centerZ = allZ.length > 0 ? allZ.reduce((a: number, b: number) => a + b, 0) / allZ.length : 5;\n\n"
    "  // Calculate scene size for camera distance\n"
    "  const maxX = allX.length > 0 ? Math.max(...data.walls.map(w => Math.max(w.x1, w.x2))) : 10;\n"
    "  const maxZ = allZ.length > 0 ? Math.max(...data.walls.map(w => Math.max(w.z1, w.z2))) : 10;\n"
    "  const sceneSize = Math.max(maxX, maxZ, 5);\n\n"
    "  return (\n"
    "    <>\n"
    "      <PerspectiveCamera\n"
    "        makeDefault\n"
    "        position={[centerX + sceneSize * 0.7, sceneSize * 0.8, centerZ + sceneSize * 0.7]}\n"
    "        fov={50}\n"
    "      />\n"
    "      <OrbitControls\n"
    "        target={[centerX, 1, centerZ]}\n"
    "        maxPolarAngle={Math.PI / 2.1}\n"
    "        minDistance={2}\n"
    "        maxDistance={sceneSize * 3}\n"
    "      />\n\n"
    "      {/* Lighting */}\n"
    "      <ambientLight intensity={0.5} />\n"
    "      <directionalLight position={[10, 15, 10]} intensity={1} castShadow />\n"
    "      <directionalLight position={[-5, 10, -5]} intensity={0.3} />\n\n"
    "      {/* Ground plane */}\n"
    "      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[centerX, -0.01, centerZ]}>\n"
    "        <planeGeometry args={[sceneSize * 3, sceneSize * 3]} />\n"
    '        <meshStandardMaterial color="#F9FAFB" />\n'
    "      </mesh>\n\n"
    "      {/* Room floors */}\n"
    "      {data.rooms.map((room: any) => (\n"
    "        <RoomFloor key={room.id} room={room} />\n"
    "      ))}\n\n"
    "      {/* Walls */}\n"
    "      {data.walls.map((wall: any) => (\n"
    "        <Wall key={wall.id} wall={wall} />\n"
    "      ))}\n\n"
    "      {/* Furniture */}\n"
    "      {data.furniture.map((item: any) => (\n"
    "        <FurnitureItem key={item.id} item={item} />\n"
    "      ))}\n\n"
    "      {/* Doors */}\n"
    "      {data.doors.map((door: any) => (\n"
    "        <Door key={door.id} door={door} />\n"
    "      ))}\n\n"
    "      {/* Windows */}\n"
    "      {data.windows.map((win: any) => (\n"
    "        <WindowMark key={win.id} win={win} />\n"
    "      ))}\n"
    "    </>\n"
    "  );\n"
    "}\n\n"
    "// Export wrapper\n"
    "export default function Scene3D({ data }: { data: SceneData }) {\n"
    "  return (\n"
    '    <div style={{ width: "100%", height: "100%" }}>\n'
    "      <Canvas shadows>\n"
    "        <Scene data={data} />\n"
    "      </Canvas>\n"
    "    </div>\n"
    "  );\n"
    "}\n"
)

# ============================================================
# 4. VIEWER PAGE
# ============================================================

files["apps/frontend/src/app/projects/[id]/viewer/page.tsx"] = (
    '"use client";\n\n'
    'import { useEffect, useState } from "react";\n'
    'import { useParams, useRouter } from "next/navigation";\n'
    'import dynamic from "next/dynamic";\n'
    'import { getSceneData, getProject } from "@/lib/api";\n\n'
    "// Dynamic import — Three.js only works client-side\n"
    'const Scene3D = dynamic(() => import("@/components/Scene3D"), {\n'
    "  ssr: false,\n"
    '  loading: () => <div className="flex items-center justify-center h-full">\n'
    '    <p className="text-gray-500">Loading 3D scene...</p></div>,\n'
    "});\n\n"
    "export default function ViewerPage() {\n"
    "  const params = useParams();\n"
    "  const router = useRouter();\n"
    "  const projectId = params.id as string;\n\n"
    "  const [sceneData, setSceneData] = useState<any>(null);\n"
    "  const [project, setProject] = useState<any>(null);\n"
    "  const [loading, setLoading] = useState(true);\n"
    '  const [error, setError] = useState("");\n\n'
    "  useEffect(() => {\n"
    "    const load = async () => {\n"
    "      try {\n"
    "        const [scene, proj] = await Promise.all([\n"
    "          getSceneData(projectId),\n"
    "          getProject(projectId),\n"
    "        ]);\n"
    "        setSceneData(scene);\n"
    "        setProject(proj);\n"
    "      } catch (err: any) {\n"
    '        setError(err?.response?.data?.detail || "Failed to load 3D scene");\n'
    "      } finally {\n"
    "        setLoading(false);\n"
    "      }\n"
    "    };\n"
    "    load();\n"
    "  }, [projectId]);\n\n"
    "  if (loading) {\n"
    "    return (\n"
    '      <div className="flex items-center justify-center min-h-screen">\n'
    '        <p className="text-gray-500 text-lg">Loading 3D scene...</p>\n'
    "      </div>\n"
    "    );\n"
    "  }\n\n"
    "  if (error) {\n"
    "    return (\n"
    '      <div className="p-8">\n'
    "        <button onClick={() => router.push(`/projects/${projectId}`)}\n"
    '          className="text-sm text-blue-600 hover:underline mb-4">&larr; Back</button>\n'
    '        <div className="bg-red-50 text-red-700 p-4 rounded-lg">\n'
    '          <p className="font-medium">Cannot load 3D scene</p>\n'
    '          <p className="text-sm mt-1">{error}</p>\n'
    '          <p className="text-sm mt-2">Make sure you have:</p>\n'
    '          <ul className="text-sm mt-1 list-disc ml-5">\n'
    "            <li>Uploaded a plan</li>\n"
    "            <li>Parsed the plan</li>\n"
    "            <li>Confirmed the plan</li>\n"
    "            <li>Generated a layout</li>\n"
    "          </ul>\n"
    "        </div>\n"
    "      </div>\n"
    "    );\n"
    "  }\n\n"
    "  return (\n"
    '    <div className="h-screen flex flex-col">\n'
    "      {/* Header */}\n"
    '      <div className="bg-white border-b px-4 py-3 flex items-center justify-between">\n'
    "        <div className=\"flex items-center gap-4\">\n"
    "          <button onClick={() => router.push(`/projects/${projectId}`)}\n"
    '            className="text-sm text-blue-600 hover:underline">&larr; Back</button>\n'
    "          <div>\n"
    '            <h1 className="text-lg font-bold">{project?.name || "3D View"}</h1>\n'
    '            <p className="text-xs text-gray-500">\n'
    "              {sceneData?.walls?.length || 0} walls | \n"
    "              {sceneData?.rooms?.length || 0} rooms | \n"
    "              {sceneData?.furniture?.length || 0} furniture\n"
    "            </p>\n"
    "          </div>\n"
    "        </div>\n"
    '        <div className="text-xs text-gray-400">\n'
    "          Drag to rotate | Scroll to zoom | Right-drag to pan\n"
    "        </div>\n"
    "      </div>\n\n"
    "      {/* 3D Canvas */}\n"
    '      <div className="flex-1 bg-gray-100">\n'
    "        {sceneData && <Scene3D data={sceneData} />}\n"
    "      </div>\n"
    "    </div>\n"
    "  );\n"
    "}\n"
)

# ============================================================
# 5. PROJECT PAGE — Step 5 active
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
    "      try { setParsedPlan(await getParsedPlan(projectId)); } catch {}\n"
    "      try { const l = await getLayouts(projectId); setHasLayout(l.items.length > 0); } catch {}\n"
    '    } catch (err) { console.error("Failed", err); }\n'
    "    finally { setLoading(false); }\n"
    "  };\n\n"
    "  useEffect(() => { fetchAll(); }, [projectId]);\n\n"
    "  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {\n"
    "    const file = e.target.files?.[0]; if (!file) return;\n"
    '    setUploading(true); setMessage("");\n'
    '    try { await uploadPlan(projectId, file); setMessage("Uploaded!"); fetchAll(); }\n'
    '    catch { setMessage("Upload failed!"); }\n'
    "    finally { setUploading(false); }\n"
    "  };\n\n"
    "  const handleParse = async () => {\n"
    '    setParsing(true); setMessage("");\n'
    '    try { await startParsing(projectId); setMessage("Parsed!"); fetchAll(); }\n'
    '    catch { setMessage("Parse failed!"); }\n'
    "    finally { setParsing(false); }\n"
    "  };\n\n"
    "  const handleLayout = async () => {\n"
    '    setGenerating(true); setMessage("");\n'
    '    try { await generateLayout(projectId); setMessage("Layout generated!"); fetchAll(); }\n'
    '    catch { setMessage("Layout failed!"); }\n'
    "    finally { setGenerating(false); }\n"
    "  };\n\n"
    '  if (loading) return <p className="text-gray-500 p-8">Loading...</p>;\n'
    '  if (!project) return <p className="text-red-500 p-8">Not found</p>;\n\n'
    "  const latest = uploads[0] || null;\n"
    "  const confirmed = parsedPlan?.is_confirmed || false;\n\n"
    "  const steps = [\n"
    '    { name: "Upload", done: !!latest },\n'
    '    { name: "Parse", done: !!parsedPlan },\n'
    '    { name: "Confirm", done: confirmed },\n'
    '    { name: "Layout", done: hasLayout },\n'
    '    { name: "3D View", done: false },\n'
    "  ];\n\n"
    "  return (\n"
    "    <div>\n"
    "      <button onClick={() => router.push('/projects')}\n"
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
    "        {steps.map((s, i) => (\n"
    '          <div key={s.name} className="flex items-center gap-1">\n'
    "            <div className={`w-7 h-7 rounded-full flex items-center justify-center text-xs font-bold ${\n"
    '              s.done ? "bg-green-500 text-white" : "bg-gray-200 text-gray-500"}`}>{i+1}</div>\n'
    '            <span className={`text-xs ${s.done ? "text-green-700" : "text-gray-400"}`}>{s.name}</span>\n'
    "            {i < steps.length - 1 && <div className={`w-8 h-0.5 ${\n"
    '              s.done ? "bg-green-500" : "bg-gray-200"}`}/>}\n'
    "          </div>\n"
    "        ))}\n"
    "      </div>\n\n"
    '      <div className="grid gap-4">\n'
    "        {/* Step 1 */}\n"
    '        <div className="border rounded-lg p-5 bg-white">\n'
    '          <h2 className="text-lg font-semibold mb-2">Step 1: Upload Plan</h2>\n'
    "          <input type=\"file\" accept=\".png,.jpg,.jpeg,.pdf\" onChange={handleUpload}\n"
    "            disabled={uploading}\n"
    '            className="block w-full text-sm text-gray-500 file:mr-4 file:py-2 file:px-4 file:rounded-lg file:border-0 file:bg-blue-50 file:text-blue-700" />\n'
    "          {latest && (\n"
    '            <div className="mt-3 p-3 bg-green-50 rounded">\n'
    '              <p className="text-sm text-green-800">Uploaded: {latest.original_filename}</p>\n'
    "              {latest.file_type !== 'pdf' && (\n"
    '                <img src={getUploadFileUrl(projectId, latest.id)} className="mt-2 max-h-32 rounded border" />\n'
    "              )}\n"
    "            </div>\n"
    "          )}\n"
    "        </div>\n\n"
    "        {/* Step 2 */}\n"
    '        <div className="border rounded-lg p-5 bg-white">\n'
    '          <h2 className="text-lg font-semibold mb-2">Step 2: Parse Plan</h2>\n'
    "          <button onClick={handleParse} disabled={parsing || !latest}\n"
    '            className="bg-green-600 text-white px-6 py-2 rounded-lg hover:bg-green-700 disabled:opacity-50">\n'
    "            {parsing ? 'Parsing...' : 'Parse Plan'}</button>\n"
    "          {parsedPlan?.data && (\n"
    '            <div className="mt-3 flex gap-3 text-sm text-gray-600">\n'
    "              <span>{parsedPlan.data.rooms?.length || 0} rooms</span>\n"
    "              <span>{parsedPlan.data.walls?.length || 0} walls</span>\n"
    "            </div>\n"
    "          )}\n"
    "        </div>\n\n"
    "        {/* Step 3 */}\n"
    '        <div className="border rounded-lg p-5 bg-white">\n'
    '          <h2 className="text-lg font-semibold mb-2">Step 3: Edit & Confirm Plan</h2>\n'
    '          <p className="text-sm text-gray-500 mb-3">Draw rooms, set types, confirm</p>\n'
    "          <button onClick={() => router.push(`/projects/${projectId}/confirm`)}\n"
    "            disabled={!parsedPlan}\n"
    '            className="bg-orange-600 text-white px-6 py-2 rounded-lg hover:bg-orange-700 disabled:opacity-50">\n'
    "            {confirmed ? 'Edit Plan' : 'Edit & Confirm'}</button>\n"
    "          {confirmed && <span className=\"ml-3 text-green-600 text-sm\">Confirmed!</span>}\n"
    "        </div>\n\n"
    "        {/* Step 4 */}\n"
    "        <div className={`border rounded-lg p-5 ${confirmed ? 'bg-white' : 'bg-gray-50 opacity-60'}`}>\n"
    '          <h2 className="text-lg font-semibold mb-2">Step 4: Generate Layout</h2>\n'
    '          <p className="text-sm text-gray-500 mb-3">Auto-place furniture</p>\n'
    "          <div className=\"flex gap-3\">\n"
    "            <button onClick={handleLayout} disabled={generating || !confirmed}\n"
    '              className="bg-purple-600 text-white px-6 py-2 rounded-lg hover:bg-purple-700 disabled:opacity-50">\n'
    "              {generating ? 'Generating...' : 'Generate Layout'}</button>\n"
    "            {hasLayout && (\n"
    "              <button onClick={() => router.push(`/projects/${projectId}/layout`)}\n"
    '                className="border border-purple-600 text-purple-600 px-6 py-2 rounded-lg hover:bg-purple-50">\n'
    "                View 2D Layout</button>\n"
    "            )}\n"
    "          </div>\n"
    "        </div>\n\n"
    "        {/* Step 5: 3D VIEW */}\n"
    "        <div className={`border rounded-lg p-5 ${hasLayout ? 'bg-white' : 'bg-gray-50 opacity-60'}`}>\n"
    '          <h2 className="text-lg font-semibold mb-2">Step 5: View in 3D</h2>\n'
    '          <p className="text-sm text-gray-500 mb-3">Explore your apartment in 3D</p>\n'
    "          <button onClick={() => router.push(`/projects/${projectId}/viewer`)}\n"
    "            disabled={!hasLayout}\n"
    '            className="bg-indigo-600 text-white px-6 py-2 rounded-lg hover:bg-indigo-700 disabled:opacity-50">\n'
    "            Open 3D Viewer</button>\n"
    "        </div>\n"
    "      </div>\n"
    "    </div>\n"
    "  );\n"
    "}\n"
)

# ============================================================
# 6. LAYOUT PAGE — fix import (add types)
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
    "    const load = async () => {\n"
    "      try {\n"
    "        const [parsed, layouts] = await Promise.all([\n"
    "          getParsedPlan(projectId), getLayouts(projectId),\n"
    "        ]);\n"
    "        setParsedPlan(parsed);\n"
    "        if (layouts.items.length > 0) setLayout(layouts.items[0]);\n"
    '      } catch (err) { console.error("Failed", err); }\n'
    "      finally { setLoading(false); }\n"
    "    };\n"
    "    load();\n"
    "  }, [projectId]);\n\n"
    '  if (loading) return <p className="text-gray-500 p-8">Loading...</p>;\n'
    '  if (!parsedPlan || !layout) return <p className="text-red-500 p-8">No layout found.</p>;\n\n'
    "  const data = parsedPlan.data;\n"
    "  const furniture = layout.furniture || [];\n\n"
    "  const calcViewBox = () => {\n"
    "    let ax: number[] = [], ay: number[] = [];\n"
    "    data.rooms.forEach((r: any) => r.polygon.forEach((p: number[]) => { ax.push(p[0]); ay.push(p[1]); }));\n"
    "    data.walls.forEach((w: any) => { ax.push(w.start[0], w.end[0]); ay.push(w.start[1], w.end[1]); });\n"
    "    furniture.forEach((f: any) => { ax.push(f.x, f.x + f.width); ay.push(f.y, f.y + f.height); });\n"
    '    if (ax.length === 0) return "0 0 1000 850";\n'
    "    const pad = 30;\n"
    "    return `${Math.min(...ax)-pad} ${Math.min(...ay)-pad} ${Math.max(...ax)-Math.min(...ax)+pad*2} ${Math.max(...ay)-Math.min(...ay)+pad*2}`;\n"
    "  };\n\n"
    '  const roomColors: Record<string, string> = { living_room: "#DBEAFE", kitchen: "#FEF3C7", bedroom: "#E0E7FF", bathroom: "#D1FAE5", corridor: "#F3F4F6" };\n\n'
    "  return (\n"
    "    <div>\n"
    "      <button onClick={() => router.push(`/projects/${projectId}`)}\n"
    '        className="text-sm text-blue-600 hover:underline mb-2">&larr; Back</button>\n'
    '      <h1 className="text-2xl font-bold mb-4">Furniture Layout (2D)</h1>\n\n'
    '      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">\n'
    '        <div className="lg:col-span-2 border rounded-lg p-4 bg-white">\n'
    '          <svg viewBox={calcViewBox()} className="w-full border rounded bg-gray-50" style={{minHeight:"400px"}}>\n'
    "            {data.walls.map((w: any) => (\n"
    '              <line key={w.id} x1={w.start[0]} y1={w.start[1]} x2={w.end[0]} y2={w.end[1]} stroke="#374151" strokeWidth="3" strokeLinecap="round" />\n'
    "            ))}\n"
    "            {data.rooms.map((r: any) => (\n"
    '              <polygon key={r.id} points={r.polygon.map((p:number[]) => `${p[0]},${p[1]}`).join(" ")} fill={roomColors[r.type]||"#F0F0F0"} fillOpacity="0.3" />\n'
    "            ))}\n"
    "            {furniture.map((f: any) => (\n"
    '              <g key={f.id}>\n'
    '                <rect x={f.x} y={f.y} width={f.width} height={f.height} fill={f.color||"#8B5CF6"} fillOpacity="0.7" stroke="#4C1D95" strokeWidth="1" rx="3" />\n'
    '                <text x={f.x+f.width/2} y={f.y+f.height/2+4} textAnchor="middle" fontSize="9" fill="#fff" fontWeight="bold">{f.name}</text>\n'
    "              </g>\n"
    "            ))}\n"
    "          </svg>\n"
    "        </div>\n"
    '        <div className="border rounded-lg p-4 bg-white">\n'
    '          <h2 className="font-semibold mb-3">Furniture ({furniture.length})</h2>\n'
    '          <div className="space-y-1 max-h-96 overflow-y-auto">\n'
    "            {furniture.map((f: any) => (\n"
    '              <div key={f.id} className="flex items-center gap-2 bg-gray-50 px-3 py-2 rounded text-sm">\n'
    '                <span className="w-3 h-3 rounded" style={{backgroundColor: f.color}}></span>\n'
    "                <span>{f.name}</span>\n"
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

def create():
    print("=" * 50)
    print("  3D VIEWER - MVP1 FINAL")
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