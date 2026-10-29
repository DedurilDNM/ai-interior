import os

BASE_DIR = "."
files = {}

# ============================================================
# 1. BACKEND — обновляем PUT parsed-plan (принимает правки)
# ============================================================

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

# ============================================================
# 2. FRONTEND — api.ts обновляем saveParsedPlan
# ============================================================

files["apps/frontend/src/lib/api.ts"] = (
    'import axios from "axios";\n\n'
    'const API_URL = "http://localhost:8000/api/v1";\n'
    "const api = axios.create({ baseURL: API_URL });\n\n"
    "// Projects\n"
    "export async function getProjects() { return (await api.get('/projects/')).data; }\n"
    "export async function getProject(id: string) { return (await api.get(`/projects/${id}`)).data; }\n"
    'export async function createProject(name: string, styleId = "minimalism") {\n'
    "  return (await api.post('/projects/', { name, style_id: styleId })).data;\n"
    "}\n"
    "export async function deleteProject(id: string) { await api.delete(`/projects/${id}`); }\n\n"
    "// Upload\n"
    "export async function uploadPlan(projectId: string, file: File) {\n"
    "  const fd = new FormData();\n"
    '  fd.append("file", file);\n'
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
    "// Parsing\n"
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
    "  return (await api.put(`/projects/${projectId}/parsed-plan`, {\n"
    "    data: data,\n"
    "    is_confirmed: confirm,\n"
    "  })).data;\n"
    "}\n\n"
    "// Layout\n"
    "export async function generateLayout(projectId: string) {\n"
    "  return (await api.post(`/projects/${projectId}/generate-layout`)).data;\n"
    "}\n"
    "export async function getLayouts(projectId: string) {\n"
    "  return (await api.get(`/projects/${projectId}/layouts`)).data;\n"
    "}\n\n"
    "export default api;\n"
)

# ============================================================
# 3. CONFIRM PAGE — рисование комнат мышью
# ============================================================

files["apps/frontend/src/app/projects/[id]/confirm/page.tsx"] = (
    '"use client";\n\n'
    'import { useEffect, useState, useRef } from "react";\n'
    'import { useParams, useRouter } from "next/navigation";\n'
    'import { getParsedPlan, saveParsedPlan, getUploads, getUploadFileUrl } from "@/lib/api";\n\n'
    "const ROOM_TYPES = [\n"
    '  { value: "living_room", label: "Living Room", color: "#DBEAFE" },\n'
    '  { value: "bedroom", label: "Bedroom", color: "#E0E7FF" },\n'
    '  { value: "kitchen", label: "Kitchen", color: "#FEF3C7" },\n'
    '  { value: "bathroom", label: "Bathroom", color: "#D1FAE5" },\n'
    '  { value: "corridor", label: "Corridor", color: "#F3F4F6" },\n'
    "];\n\n"
    "const ROOM_COLORS: Record<string, string> = {};\n"
    "ROOM_TYPES.forEach(t => { ROOM_COLORS[t.value] = t.color; });\n\n"
    "interface RoomData {\n"
    "  id: string;\n"
    "  type: string;\n"
    "  label: string;\n"
    "  polygon: number[][];\n"
    "  area_sqm: number;\n"
    "}\n\n"
    "export default function ConfirmPlanPage() {\n"
    "  const params = useParams();\n"
    "  const router = useRouter();\n"
    "  const projectId = params.id as string;\n"
    "  const svgRef = useRef<SVGSVGElement>(null);\n\n"
    "  const [parsedPlan, setParsedPlan] = useState<any>(null);\n"
    "  const [rooms, setRooms] = useState<RoomData[]>([]);\n"
    "  const [walls, setWalls] = useState<any[]>([]);\n"
    "  const [doors, setDoors] = useState<any[]>([]);\n"
    "  const [windows, setWindows] = useState<any[]>([]);\n"
    "  const [latestUpload, setLatestUpload] = useState<any>(null);\n"
    "  const [loading, setLoading] = useState(true);\n"
    "  const [saving, setSaving] = useState(false);\n\n"
    "  // Drawing state\n"
    '  const [mode, setMode] = useState<"select" | "draw">("select");\n'
    "  const [drawStart, setDrawStart] = useState<{x: number, y: number} | null>(null);\n"
    "  const [drawCurrent, setDrawCurrent] = useState<{x: number, y: number} | null>(null);\n"
    '  const [newRoomType, setNewRoomType] = useState("bedroom");\n'
    "  const [selectedRoom, setSelectedRoom] = useState<string | null>(null);\n\n"
    "  useEffect(() => {\n"
    "    const load = async () => {\n"
    "      try {\n"
    "        const [parsed, uploadsData] = await Promise.all([\n"
    "          getParsedPlan(projectId), getUploads(projectId),\n"
    "        ]);\n"
    "        setParsedPlan(parsed);\n"
    "        if (parsed.data) {\n"
    "          setRooms(parsed.data.rooms || []);\n"
    "          setWalls(parsed.data.walls || []);\n"
    "          setDoors(parsed.data.doors || []);\n"
    "          setWindows(parsed.data.windows || []);\n"
    "        }\n"
    "        if (uploadsData.items.length > 0) setLatestUpload(uploadsData.items[0]);\n"
    "      } catch (err) {\n"
    '        console.error("Load failed", err);\n'
    "      } finally { setLoading(false); }\n"
    "    };\n"
    "    load();\n"
    "  }, [projectId]);\n\n"
    "  // SVG coordinate helpers\n"
    "  const getSvgPoint = (e: React.MouseEvent) => {\n"
    "    const svg = svgRef.current;\n"
    "    if (!svg) return { x: 0, y: 0 };\n"
    "    const rect = svg.getBoundingClientRect();\n"
    "    const vb = svg.viewBox.baseVal;\n"
    "    const x = ((e.clientX - rect.left) / rect.width) * vb.width + vb.x;\n"
    "    const y = ((e.clientY - rect.top) / rect.height) * vb.height + vb.y;\n"
    "    return { x: Math.round(x), y: Math.round(y) };\n"
    "  };\n\n"
    "  const handleSvgClick = (e: React.MouseEvent) => {\n"
    '    if (mode !== "draw") return;\n'
    "    const pt = getSvgPoint(e);\n\n"
    "    if (!drawStart) {\n"
    "      setDrawStart(pt);\n"
    "      setDrawCurrent(pt);\n"
    "    } else {\n"
    "      // Create room from two corners\n"
    "      const x1 = Math.min(drawStart.x, pt.x);\n"
    "      const y1 = Math.min(drawStart.y, pt.y);\n"
    "      const x2 = Math.max(drawStart.x, pt.x);\n"
    "      const y2 = Math.max(drawStart.y, pt.y);\n\n"
    "      if (x2 - x1 > 20 && y2 - y1 > 20) {\n"
    "        const roomInfo = ROOM_TYPES.find(r => r.value === newRoomType);\n"
    "        const newRoom: RoomData = {\n"
    "          id: `room_${Date.now()}`,\n"
    "          type: newRoomType,\n"
    '          label: roomInfo?.label || "Room",\n'
    "          polygon: [[x1,y1],[x2,y1],[x2,y2],[x1,y2]],\n"
    "          area_sqm: 0,\n"
    "        };\n"
    "        setRooms(prev => [...prev, newRoom]);\n"
    "      }\n"
    "      setDrawStart(null);\n"
    "      setDrawCurrent(null);\n"
    '      setMode("select");\n'
    "    }\n"
    "  };\n\n"
    "  const handleSvgMove = (e: React.MouseEvent) => {\n"
    '    if (mode === "draw" && drawStart) {\n'
    "      setDrawCurrent(getSvgPoint(e));\n"
    "    }\n"
    "  };\n\n"
    "  // Room operations\n"
    "  const deleteRoom = (id: string) => {\n"
    "    setRooms(prev => prev.filter(r => r.id !== id));\n"
    "    if (selectedRoom === id) setSelectedRoom(null);\n"
    "  };\n\n"
    "  const updateRoomType = (id: string, type: string) => {\n"
    "    const info = ROOM_TYPES.find(r => r.value === type);\n"
    "    setRooms(prev => prev.map(r =>\n"
    '      r.id === id ? { ...r, type, label: info?.label || "Room" } : r\n'
    "    ));\n"
    "  };\n\n"
    "  const updateRoomLabel = (id: string, label: string) => {\n"
    "    setRooms(prev => prev.map(r =>\n"
    "      r.id === id ? { ...r, label } : r\n"
    "    ));\n"
    "  };\n\n"
    "  // Save\n"
    "  const handleSave = async (confirm: boolean) => {\n"
    "    setSaving(true);\n"
    "    try {\n"
    "      const data = {\n"
    "        rooms, walls, doors, windows,\n"
    "        labels: rooms.map(r => {\n"
    "          const xs = r.polygon.map(p => p[0]);\n"
    "          const ys = r.polygon.map(p => p[1]);\n"
    "          return {\n"
    "            text: r.label,\n"
    "            position: [\n"
    "              Math.round(xs.reduce((a,b) => a+b, 0) / xs.length),\n"
    "              Math.round(ys.reduce((a,b) => a+b, 0) / ys.length),\n"
    "            ],\n"
    "          };\n"
    "        }),\n"
    "        scale: parsedPlan?.data?.scale || { pixels_per_meter: 100, unit: 'm', estimated: true },\n"
    "      };\n"
    "      await saveParsedPlan(projectId, data, confirm);\n"
    "      if (confirm) {\n"
    '        alert("Plan confirmed!");\n'
    "        router.push(`/projects/${projectId}`);\n"
    "      } else {\n"
    '        alert("Saved!");\n'
    "      }\n"
    "    } catch (err) {\n"
    '      alert("Save failed!");\n'
    "    } finally { setSaving(false); }\n"
    "  };\n\n"
    "  // ViewBox\n"
    "  const calcViewBox = () => {\n"
    "    let ax: number[] = [], ay: number[] = [];\n"
    "    walls.forEach((w: any) => { ax.push(w.start[0], w.end[0]); ay.push(w.start[1], w.end[1]); });\n"
    "    rooms.forEach((r: any) => r.polygon.forEach((p: number[]) => { ax.push(p[0]); ay.push(p[1]); }));\n"
    '    if (ax.length === 0) return "0 0 1000 850";\n'
    "    const pad = 50;\n"
    "    return `${Math.min(...ax)-pad} ${Math.min(...ay)-pad} ${Math.max(...ax)-Math.min(...ax)+pad*2} ${Math.max(...ay)-Math.min(...ay)+pad*2}`;\n"
    "  };\n\n"
    '  if (loading) return <p className="text-gray-500 p-8">Loading...</p>;\n'
    '  if (!parsedPlan) return <p className="text-red-500 p-8">No parsed plan. Parse first.</p>;\n\n'
    "  return (\n"
    "    <div>\n"
    "      {/* Header */}\n"
    '      <div className="flex items-center justify-between mb-4">\n'
    "        <div>\n"
    "          <button onClick={() => router.push(`/projects/${projectId}`)}\n"
    '            className="text-sm text-blue-600 hover:underline mb-1">&larr; Back</button>\n'
    '          <h1 className="text-2xl font-bold">Edit & Confirm Plan</h1>\n'
    '          <p className="text-sm text-gray-500 mt-1">\n'
    "            Draw rooms on the plan, set types, then confirm\n"
    "          </p>\n"
    "        </div>\n"
    '        <div className="flex gap-2">\n'
    "          <button onClick={() => handleSave(false)} disabled={saving}\n"
    '            className="border px-4 py-2 rounded-lg hover:bg-gray-50 disabled:opacity-50">\n'
    "            Save Draft</button>\n"
    "          <button onClick={() => handleSave(true)} disabled={saving || rooms.length === 0}\n"
    '            className="bg-green-600 text-white px-6 py-2 rounded-lg hover:bg-green-700 disabled:opacity-50">\n'
    "            {saving ? \"Saving...\" : \"Confirm Plan\"}</button>\n"
    "        </div>\n"
    "      </div>\n\n"
    "      {/* Toolbar */}\n"
    '      <div className="flex items-center gap-3 mb-4 p-3 bg-gray-100 rounded-lg">\n'
    "        <button\n"
    '          onClick={() => { setMode("draw"); setDrawStart(null); }}\n'
    "          className={`px-4 py-2 rounded-lg text-sm font-medium ${\n"
    '            mode === "draw"\n'
    '              ? "bg-blue-600 text-white"\n'
    '              : "bg-white border hover:bg-gray-50"\n'
    "          }`}\n"
    "        >\n"
    "          + Draw Room\n"
    "        </button>\n"
    "        <button\n"
    '          onClick={() => { setMode("select"); setDrawStart(null); setDrawCurrent(null); }}\n'
    "          className={`px-4 py-2 rounded-lg text-sm font-medium ${\n"
    '            mode === "select"\n'
    '              ? "bg-gray-700 text-white"\n'
    '              : "bg-white border hover:bg-gray-50"\n'
    "          }`}\n"
    "        >\n"
    "          Select\n"
    "        </button>\n\n"
    '        {mode === "draw" && (\n'
    "          <>\n"
    '            <span className="text-sm text-gray-500 ml-2">Room type:</span>\n'
    "            <select value={newRoomType} onChange={e => setNewRoomType(e.target.value)}\n"
    '              className="border rounded px-2 py-1 text-sm">\n'
    "              {ROOM_TYPES.map(t => (\n"
    "                <option key={t.value} value={t.value}>{t.label}</option>\n"
    "              ))}\n"
    "            </select>\n"
    '            <span className="text-sm text-blue-600 ml-2">\n'
    "              {drawStart ? \"Click second corner\" : \"Click first corner on the plan\"}\n"
    "            </span>\n"
    "          </>\n"
    "        )}\n\n"
    '        <span className="ml-auto text-sm text-gray-500">\n'
    "          {rooms.length} room{rooms.length !== 1 ? \"s\" : \"\"}\n"
    "        </span>\n"
    "      </div>\n\n"
    '      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">\n'
    "        {/* SVG Canvas */}\n"
    '        <div className="lg:col-span-2 border rounded-lg p-3 bg-white">\n'
    "          <svg\n"
    "            ref={svgRef}\n"
    "            viewBox={calcViewBox()}\n"
    "            className={`w-full border rounded bg-gray-50 ${\n"
    '              mode === "draw" ? "cursor-crosshair" : "cursor-default"\n'
    "            }`}\n"
    '            style={{ minHeight: "450px" }}\n'
    "            onClick={handleSvgClick}\n"
    "            onMouseMove={handleSvgMove}\n"
    "          >\n"
    "            {/* Walls */}\n"
    "            {walls.map((w: any) => (\n"
    "              <line key={w.id} x1={w.start[0]} y1={w.start[1]} x2={w.end[0]} y2={w.end[1]}\n"
    '                stroke="#374151" strokeWidth={w.thickness || 6} strokeLinecap="round" />\n'
    "            ))}\n\n"
    "            {/* Rooms */}\n"
    "            {rooms.map((room) => {\n"
    '              const pts = room.polygon.map(p => `${p[0]},${p[1]}`).join(" ");\n'
    "              const xs = room.polygon.map(p => p[0]);\n"
    "              const ys = room.polygon.map(p => p[1]);\n"
    "              const cx = xs.reduce((a,b) => a+b, 0) / xs.length;\n"
    "              const cy = ys.reduce((a,b) => a+b, 0) / ys.length;\n"
    "              const isSelected = selectedRoom === room.id;\n"
    "              return (\n"
    '                <g key={room.id} onClick={(e) => { e.stopPropagation(); if (mode === "select") setSelectedRoom(room.id); }}>\n'
    "                  <polygon points={pts}\n"
    '                    fill={ROOM_COLORS[room.type] || "#F0F0F0"}\n'
    '                    fillOpacity="0.5"\n'
    '                    stroke={isSelected ? "#2563EB" : "#9CA3AF"}\n'
    '                    strokeWidth={isSelected ? "3" : "1"}\n'
    '                    strokeDasharray={isSelected ? "8,4" : "none"} />\n'
    "                  <text x={cx} y={cy - 6}\n"
    '                    textAnchor="middle" fontSize="13" fill="#374151" fontWeight="bold"\n'
    '                    style={{ pointerEvents: "none" }}>\n'
    "                    {room.label}\n"
    "                  </text>\n"
    "                  <text x={cx} y={cy + 12}\n"
    '                    textAnchor="middle" fontSize="10" fill="#6B7280"\n'
    '                    style={{ pointerEvents: "none" }}>\n'
    "                    {room.type}\n"
    "                  </text>\n"
    "                </g>\n"
    "              );\n"
    "            })}\n\n"
    "            {/* Doors */}\n"
    "            {doors.map((d: any) => (\n"
    '              <circle key={d.id} cx={d.position[0]} cy={d.position[1]} r={8}\n'
    '                fill="#EF4444" stroke="#fff" strokeWidth="2" />\n'
    "            ))}\n\n"
    "            {/* Windows */}\n"
    "            {windows.map((w: any) => (\n"
    '              <rect key={w.id} x={w.position[0]-w.width/2} y={w.position[1]-4}\n'
    '                width={w.width} height={8} fill="#3B82F6" rx="2" />\n'
    "            ))}\n\n"
    "            {/* Drawing preview */}\n"
    "            {drawStart && drawCurrent && (\n"
    "              <rect\n"
    "                x={Math.min(drawStart.x, drawCurrent.x)}\n"
    "                y={Math.min(drawStart.y, drawCurrent.y)}\n"
    "                width={Math.abs(drawCurrent.x - drawStart.x)}\n"
    "                height={Math.abs(drawCurrent.y - drawStart.y)}\n"
    '                fill={ROOM_COLORS[newRoomType] || "#DDD"}\n'
    '                fillOpacity="0.4"\n'
    '                stroke="#2563EB"\n'
    '                strokeWidth="2"\n'
    '                strokeDasharray="6,3"\n'
    "              />\n"
    "            )}\n"
    "          </svg>\n\n"
    '          <div className="flex gap-4 mt-2 text-xs text-gray-500">\n'
    '            <span className="flex items-center gap-1">\n'
    '              <span className="w-3 h-0.5 bg-gray-700 inline-block"></span> Walls</span>\n'
    '            <span className="flex items-center gap-1">\n'
    '              <span className="w-3 h-3 rounded-full bg-red-500 inline-block"></span> Doors</span>\n'
    '            <span className="flex items-center gap-1">\n'
    '              <span className="w-3 h-3 rounded bg-blue-500 inline-block"></span> Windows</span>\n'
    "          </div>\n"
    "        </div>\n\n"
    "        {/* Room List Panel */}\n"
    '        <div className="border rounded-lg p-4 bg-white">\n'
    '          <h2 className="font-semibold mb-3">Rooms ({rooms.length})</h2>\n\n'
    "          {rooms.length === 0 ? (\n"
    '            <div className="text-center py-8 text-gray-400">\n'
    '              <p className="mb-2">No rooms yet</p>\n'
    '              <p className="text-sm">Click &quot;Draw Room&quot; and draw rectangles on the plan</p>\n'
    "            </div>\n"
    "          ) : (\n"
    '            <div className="space-y-3">\n'
    "              {rooms.map((room) => (\n"
    "                <div key={room.id}\n"
    "                  className={`border rounded-lg p-3 ${\n"
    '                    selectedRoom === room.id ? "border-blue-500 bg-blue-50" : "hover:bg-gray-50"\n'
    "                  }`}\n"
    '                  onClick={() => setSelectedRoom(room.id)}>\n'
    "                  {/* Room name */}\n"
    "                  <input\n"
    '                    type="text"\n'
    "                    value={room.label}\n"
    "                    onChange={(e) => updateRoomLabel(room.id, e.target.value)}\n"
    '                    className="w-full font-medium text-sm border-b border-transparent hover:border-gray-300 focus:border-blue-500 focus:outline-none px-1 py-0.5 bg-transparent"\n'
    "                  />\n\n"
    "                  {/* Room type selector */}\n"
    '                  <div className="flex items-center gap-2 mt-2">\n'
    "                    <select value={room.type}\n"
    "                      onChange={(e) => updateRoomType(room.id, e.target.value)}\n"
    '                      className="border rounded px-2 py-1 text-xs flex-1">\n'
    "                      {ROOM_TYPES.map(t => (\n"
    "                        <option key={t.value} value={t.value}>{t.label}</option>\n"
    "                      ))}\n"
    "                    </select>\n\n"
    "                    {/* Color indicator */}\n"
    '                    <span className="w-4 h-4 rounded"\n'
    '                      style={{ backgroundColor: ROOM_COLORS[room.type] || "#ccc" }}></span>\n\n'
    "                    {/* Delete */}\n"
    "                    <button onClick={(e) => { e.stopPropagation(); deleteRoom(room.id); }}\n"
    '                      className="text-red-400 hover:text-red-600 text-xs px-1">\n'
    "                      Del\n"
    "                    </button>\n"
    "                  </div>\n"
    "                </div>\n"
    "              ))}\n"
    "            </div>\n"
    "          )}\n\n"
    "          {/* Summary */}\n"
    "          {rooms.length > 0 && (\n"
    '            <div className="mt-4 pt-3 border-t">\n'
    '              <div className="grid grid-cols-2 gap-2 text-center">\n'
    "                {[\n"
    '                  ["Rooms", rooms.length],\n'
    '                  ["Walls", walls.length],\n'
    '                  ["Doors", doors.length],\n'
    '                  ["Windows", windows.length],\n'
    "                ].map(([label, count]) => (\n"
    '                  <div key={label as string} className="bg-gray-50 p-2 rounded">\n'
    '                    <p className="text-lg font-bold">{count}</p>\n'
    '                    <p className="text-xs text-gray-500">{label}</p>\n'
    "                  </div>\n"
    "                ))}\n"
    "              </div>\n"
    "            </div>\n"
    "          )}\n\n"
    "          {/* Original image */}\n"
    "          {latestUpload && latestUpload.file_type !== 'pdf' && (\n"
    '            <div className="mt-4 pt-3 border-t">\n'
    '              <h3 className="text-sm font-medium text-gray-600 mb-2">Original</h3>\n'
    "              <img src={getUploadFileUrl(projectId, latestUpload.id)}\n"
    '                alt="Original" className="w-full rounded border" />\n'
    "            </div>\n"
    "          )}\n"
    "        </div>\n"
    "      </div>\n"
    "    </div>\n"
    "  );\n"
    "}\n"
)


def create():
    print("=" * 50)
    print("  CONFIRM PAGE WITH ROOM DRAWING")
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