import os

BASE_DIR = "apps/frontend"

files = {}

# ─── API клиент ───
files["src/lib/api.ts"] = (
    'import axios from "axios";\n\n'
    'const api = axios.create({\n'
    '  baseURL: "http://localhost:8000/api/v1",\n'
    '  headers: {\n'
    '    "Content-Type": "application/json",\n'
    "  },\n"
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
    "export async function createProject(name: string, styleId: string = \"minimalism\") {\n"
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
    "    headers: {\n"
    '      "Content-Type": "multipart/form-data",\n'
    "    },\n"
    "  });\n"
    "  return res.data;\n"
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

# ─── Типы ───
files["src/lib/types.ts"] = (
    "export interface Project {\n"
    "  id: string;\n"
    "  name: string;\n"
    "  style_id: string;\n"
    "  status: string;\n"
    "  created_at: string;\n"
    "  updated_at: string;\n"
    "}\n\n"
    "export interface ProjectListResponse {\n"
    "  items: Project[];\n"
    "  total: number;\n"
    "}\n\n"
    "export interface UploadedPlan {\n"
    "  id: string;\n"
    "  project_id: string;\n"
    "  original_filename: string;\n"
    "  file_path: string;\n"
    "  file_type: string;\n"
    "  file_size: number;\n"
    "  uploaded_at: string;\n"
    "}\n\n"
    "export interface Room {\n"
    "  id: string;\n"
    "  type: string;\n"
    "  label: string;\n"
    "  polygon: number[][];\n"
    "  area_sqm: number;\n"
    "}\n\n"
    "export interface Wall {\n"
    "  id: string;\n"
    "  start: number[];\n"
    "  end: number[];\n"
    "  thickness: number;\n"
    "}\n\n"
    "export interface Door {\n"
    "  id: string;\n"
    "  position: number[];\n"
    "  width: number;\n"
    "}\n\n"
    "export interface Window {\n"
    "  id: string;\n"
    "  position: number[];\n"
    "  width: number;\n"
    "}\n\n"
    "export interface ParsedPlanData {\n"
    "  rooms: Room[];\n"
    "  walls: Wall[];\n"
    "  doors: Door[];\n"
    "  windows: Window[];\n"
    "  labels: any[];\n"
    "  scale: any;\n"
    "}\n\n"
    "export interface ParsedPlan {\n"
    "  id: string;\n"
    "  project_id: string;\n"
    "  version: number;\n"
    "  is_confirmed: boolean;\n"
    "  data: ParsedPlanData | null;\n"
    "  created_at: string;\n"
    "  updated_at: string;\n"
    "}\n\n"
    "export interface ProcessingJob {\n"
    "  id: string;\n"
    "  project_id: string;\n"
    "  type: string;\n"
    "  status: string;\n"
    "  progress: number;\n"
    "  stage: string;\n"
    "  error_message: string | null;\n"
    "  created_at: string;\n"
    "}\n\n"
    "// Status badge colors\n"
    "export const STATUS_COLORS: Record<string, string> = {\n"
    '  draft: "bg-gray-200 text-gray-800",\n'
    '  uploaded: "bg-blue-200 text-blue-800",\n'
    '  parsing: "bg-yellow-200 text-yellow-800",\n'
    '  parsed: "bg-orange-200 text-orange-800",\n'
    '  confirmed: "bg-green-200 text-green-800",\n'
    '  failed: "bg-red-200 text-red-800",\n'
    "};\n"
)

# ─── Главная страница (/) ───
files["src/app/page.tsx"] = (
    '"use client";\n\n'
    'import { useRouter } from "next/navigation";\n'
    'import { useEffect } from "react";\n\n'
    "export default function Home() {\n"
    "  const router = useRouter();\n\n"
    "  useEffect(() => {\n"
    '    router.push("/projects");\n'
    "  }, [router]);\n\n"
    "  return (\n"
    '    <div className="flex items-center justify-center min-h-screen">\n'
    '      <p className="text-gray-500">Redirecting...</p>\n'
    "    </div>\n"
    "  );\n"
    "}\n"
)

# ─── Layout (обёртка) ───
files["src/app/layout.tsx"] = (
    'import type { Metadata } from "next";\n'
    'import "./globals.css";\n\n'
    "export const metadata: Metadata = {\n"
    '  title: "AI Interior Planner",\n'
    '  description: "Upload a floor plan, get a 3D interior",\n'
    "};\n\n"
    "export default function RootLayout({\n"
    "  children,\n"
    "}: {\n"
    "  children: React.ReactNode;\n"
    "}) {\n"
    "  return (\n"
    '    <html lang="en">\n'
    "      <body>\n"
    '        <nav className="bg-white border-b px-6 py-4 flex items-center justify-between">\n'
    '          <a href="/projects" className="text-xl font-bold text-gray-900">\n'
    "            AI Interior Planner\n"
    "          </a>\n"
    '          <a\n'
    '            href="/projects/new"\n'
    '            className="bg-blue-600 text-white px-4 py-2 rounded-lg hover:bg-blue-700"\n'
    "          >\n"
    "            + New Project\n"
    "          </a>\n"
    "        </nav>\n"
    '        <main className="max-w-6xl mx-auto px-6 py-8">{children}</main>\n'
    "      </body>\n"
    "    </html>\n"
    "  );\n"
    "}\n"
)

# ─── Список проектов /projects ───
files["src/app/projects/page.tsx"] = (
    '"use client";\n\n'
    'import { useEffect, useState } from "react";\n'
    'import { useRouter } from "next/navigation";\n'
    'import { getProjects, deleteProject } from "@/lib/api";\n'
    'import { Project, STATUS_COLORS } from "@/lib/types";\n\n'
    "export default function ProjectsPage() {\n"
    "  const [projects, setProjects] = useState<Project[]>([]);\n"
    "  const [loading, setLoading] = useState(true);\n"
    "  const router = useRouter();\n\n"
    "  const fetchProjects = async () => {\n"
    "    try {\n"
    "      const data = await getProjects();\n"
    "      setProjects(data.items);\n"
    "    } catch (err) {\n"
    '      console.error("Failed to fetch projects", err);\n'
    "    } finally {\n"
    "      setLoading(false);\n"
    "    }\n"
    "  };\n\n"
    "  useEffect(() => {\n"
    "    fetchProjects();\n"
    "  }, []);\n\n"
    "  const handleDelete = async (id: string) => {\n"
    '    if (!confirm("Delete this project?")) return;\n'
    "    await deleteProject(id);\n"
    "    fetchProjects();\n"
    "  };\n\n"
    "  if (loading) {\n"
    '    return <p className="text-gray-500">Loading projects...</p>;\n'
    "  }\n\n"
    "  return (\n"
    "    <div>\n"
    '      <h1 className="text-2xl font-bold mb-6">Projects</h1>\n\n'
    "      {projects.length === 0 ? (\n"
    '        <div className="text-center py-12 bg-gray-50 rounded-lg">\n'
    '          <p className="text-gray-500 mb-4">No projects yet</p>\n'
    "          <a\n"
    '            href="/projects/new"\n'
    '            className="bg-blue-600 text-white px-6 py-2 rounded-lg hover:bg-blue-700"\n'
    "          >\n"
    "            Create your first project\n"
    "          </a>\n"
    "        </div>\n"
    "      ) : (\n"
    '        <div className="grid gap-4">\n'
    "          {projects.map((project) => (\n"
    "            <div\n"
    "              key={project.id}\n"
    '              className="border rounded-lg p-4 hover:shadow-md cursor-pointer bg-white flex justify-between items-center"\n'
    "            >\n"
    "              <div\n"
    '                onClick={() => router.push(`/projects/${project.id}`)}\n'
    '                className="flex-1"\n'
    "              >\n"
    '                <h2 className="text-lg font-semibold">{project.name}</h2>\n'
    '                <div className="flex items-center gap-3 mt-2">\n'
    "                  <span\n"
    "                    className={`px-2 py-1 rounded text-xs font-medium ${\n"
    '                      STATUS_COLORS[project.status] || "bg-gray-200"\n'
    "                    }`}\n"
    "                  >\n"
    "                    {project.status}\n"
    "                  </span>\n"
    '                  <span className="text-sm text-gray-500">\n'
    "                    {project.style_id}\n"
    "                  </span>\n"
    '                  <span className="text-sm text-gray-400">\n'
    "                    {new Date(project.created_at).toLocaleDateString()}\n"
    "                  </span>\n"
    "                </div>\n"
    "              </div>\n"
    "              <button\n"
    "                onClick={() => handleDelete(project.id)}\n"
    '                className="text-red-500 hover:text-red-700 ml-4"\n'
    "              >\n"
    "                Delete\n"
    "              </button>\n"
    "            </div>\n"
    "          ))}\n"
    "        </div>\n"
    "      )}\n"
    "    </div>\n"
    "  );\n"
    "}\n"
)

# ─── Создание проекта /projects/new ───
files["src/app/projects/new/page.tsx"] = (
    '"use client";\n\n'
    'import { useState } from "react";\n'
    'import { useRouter } from "next/navigation";\n'
    'import { createProject } from "@/lib/api";\n\n'
    "export default function NewProjectPage() {\n"
    '  const [name, setName] = useState("");\n'
    "  const [loading, setLoading] = useState(false);\n"
    "  const router = useRouter();\n\n"
    "  const handleSubmit = async (e: React.FormEvent) => {\n"
    "    e.preventDefault();\n"
    "    if (!name.trim()) return;\n\n"
    "    setLoading(true);\n"
    "    try {\n"
    '      const project = await createProject(name, "minimalism");\n'
    "      router.push(`/projects/${project.id}`);\n"
    "    } catch (err) {\n"
    '      console.error("Failed to create project", err);\n'
    '      alert("Failed to create project");\n'
    "    } finally {\n"
    "      setLoading(false);\n"
    "    }\n"
    "  };\n\n"
    "  return (\n"
    '    <div className="max-w-md mx-auto">\n'
    '      <h1 className="text-2xl font-bold mb-6">New Project</h1>\n\n'
    "      <form onSubmit={handleSubmit}>\n"
    '        <div className="mb-4">\n'
    '          <label className="block text-sm font-medium text-gray-700 mb-2">\n'
    "            Project Name\n"
    "          </label>\n"
    "          <input\n"
    '            type="text"\n'
    "            value={name}\n"
    "            onChange={(e) => setName(e.target.value)}\n"
    '            placeholder="e.g. My Apartment"\n'
    '            className="w-full border rounded-lg px-4 py-2 focus:outline-none focus:ring-2 focus:ring-blue-500"\n'
    "            required\n"
    "          />\n"
    "        </div>\n\n"
    '        <div className="mb-6">\n'
    '          <label className="block text-sm font-medium text-gray-700 mb-2">\n'
    "            Style\n"
    "          </label>\n"
    '          <div className="border rounded-lg px-4 py-2 bg-gray-50 text-gray-600">\n'
    "            Minimalism (default for MVP1)\n"
    "          </div>\n"
    "        </div>\n\n"
    "        <button\n"
    '          type="submit"\n'
    "          disabled={loading}\n"
    '          className="w-full bg-blue-600 text-white py-2 rounded-lg hover:bg-blue-700 disabled:opacity-50"\n'
    "        >\n"
    '          {loading ? "Creating..." : "Create Project"}\n'
    "        </button>\n"
    "      </form>\n"
    "    </div>\n"
    "  );\n"
    "}\n"
)

# ─── Детали проекта /projects/[id] ───
files["src/app/projects/[id]/page.tsx"] = (
    '"use client";\n\n'
    'import { useEffect, useState } from "react";\n'
    'import { useParams, useRouter } from "next/navigation";\n'
    'import { getProject, uploadPlan, startParsing, getParsedPlan } from "@/lib/api";\n'
    'import { Project, ParsedPlan, STATUS_COLORS } from "@/lib/types";\n\n'
    "export default function ProjectDetailPage() {\n"
    "  const params = useParams();\n"
    "  const router = useRouter();\n"
    "  const projectId = params.id as string;\n\n"
    "  const [project, setProject] = useState<Project | null>(null);\n"
    "  const [parsedPlan, setParsedPlan] = useState<ParsedPlan | null>(null);\n"
    "  const [loading, setLoading] = useState(true);\n"
    "  const [uploading, setUploading] = useState(false);\n"
    "  const [parsing, setParsing] = useState(false);\n"
    '  const [message, setMessage] = useState("");\n\n'
    "  const fetchProject = async () => {\n"
    "    try {\n"
    "      const data = await getProject(projectId);\n"
    "      setProject(data);\n"
    "    } catch (err) {\n"
    '      console.error("Failed to fetch project", err);\n'
    "    } finally {\n"
    "      setLoading(false);\n"
    "    }\n"
    "  };\n\n"
    "  const fetchParsedPlan = async () => {\n"
    "    try {\n"
    "      const data = await getParsedPlan(projectId);\n"
    "      setParsedPlan(data);\n"
    "    } catch (err) {\n"
    "      // No parsed plan yet — that's ok\n"
    "    }\n"
    "  };\n\n"
    "  useEffect(() => {\n"
    "    fetchProject();\n"
    "    fetchParsedPlan();\n"
    "  }, [projectId]);\n\n"
    "  // ── Upload ──\n"
    "  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {\n"
    "    const file = e.target.files?.[0];\n"
    "    if (!file) return;\n\n"
    "    setUploading(true);\n"
    '    setMessage("");\n'
    "    try {\n"
    "      await uploadPlan(projectId, file);\n"
    '      setMessage("File uploaded successfully!");\n'
    "      fetchProject();\n"
    "    } catch (err) {\n"
    '      setMessage("Upload failed!");\n'
    "    } finally {\n"
    "      setUploading(false);\n"
    "    }\n"
    "  };\n\n"
    "  // ── Parse ──\n"
    "  const handleParse = async () => {\n"
    "    setParsing(true);\n"
    '    setMessage("");\n'
    "    try {\n"
    "      await startParsing(projectId);\n"
    '      setMessage("Parsing completed!");\n'
    "      fetchProject();\n"
    "      fetchParsedPlan();\n"
    "    } catch (err) {\n"
    '      setMessage("Parsing failed!");\n'
    "    } finally {\n"
    "      setParsing(false);\n"
    "    }\n"
    "  };\n\n"
    "  if (loading) {\n"
    '    return <p className="text-gray-500">Loading...</p>;\n'
    "  }\n\n"
    "  if (!project) {\n"
    '    return <p className="text-red-500">Project not found</p>;\n'
    "  }\n\n"
    "  return (\n"
    "    <div>\n"
    "      {/* Header */}\n"
    '      <div className="flex items-center justify-between mb-6">\n'
    "        <div>\n"
    '          <h1 className="text-2xl font-bold">{project.name}</h1>\n'
    '          <div className="flex items-center gap-3 mt-2">\n'
    "            <span\n"
    "              className={`px-2 py-1 rounded text-xs font-medium ${\n"
    '                STATUS_COLORS[project.status] || "bg-gray-200"\n'
    "              }`}\n"
    "            >\n"
    "              {project.status}\n"
    "            </span>\n"
    '            <span className="text-sm text-gray-500">{project.style_id}</span>\n'
    "          </div>\n"
    "        </div>\n"
    "      </div>\n\n"
    "      {/* Message */}\n"
    "      {message && (\n"
    '        <div className="mb-4 p-3 bg-blue-50 text-blue-800 rounded-lg">\n'
    "          {message}\n"
    "        </div>\n"
    "      )}\n\n"
    "      {/* Steps */}\n"
    '      <div className="grid gap-4">\n\n'
    "        {/* Step 1: Upload */}\n"
    '        <div className="border rounded-lg p-6 bg-white">\n'
    '          <h2 className="text-lg font-semibold mb-3">Step 1: Upload Plan</h2>\n'
    '          <p className="text-sm text-gray-500 mb-4">Upload a PNG, JPG, or PDF floor plan</p>\n'
    "          <input\n"
    '            type="file"\n'
    '            accept=".png,.jpg,.jpeg,.pdf"\n'
    "            onChange={handleUpload}\n"
    "            disabled={uploading}\n"
    '            className="block w-full text-sm text-gray-500 file:mr-4 file:py-2 file:px-4 file:rounded-lg file:border-0 file:bg-blue-50 file:text-blue-700 hover:file:bg-blue-100"\n'
    "          />\n"
    "          {uploading && (\n"
    '            <p className="text-sm text-blue-600 mt-2">Uploading...</p>\n'
    "          )}\n"
    "        </div>\n\n"
    "        {/* Step 2: Parse */}\n"
    '        <div className="border rounded-lg p-6 bg-white">\n'
    '          <h2 className="text-lg font-semibold mb-3">Step 2: Parse Plan</h2>\n'
    '          <p className="text-sm text-gray-500 mb-4">Detect walls, rooms, doors, windows</p>\n'
    "          <button\n"
    "            onClick={handleParse}\n"
    '            disabled={parsing || project.status === "draft"}\n'
    '            className="bg-green-600 text-white px-6 py-2 rounded-lg hover:bg-green-700 disabled:opacity-50"\n'
    "          >\n"
    '            {parsing ? "Parsing..." : "Parse Plan"}\n'
    "          </button>\n"
    "        </div>\n\n"
    "        {/* Step 3: Confirm */}\n"
    '        <div className="border rounded-lg p-6 bg-white">\n'
    '          <h2 className="text-lg font-semibold mb-3">Step 3: Confirm Plan</h2>\n'
    '          <p className="text-sm text-gray-500 mb-4">Review and confirm the parsed result</p>\n'
    "          <button\n"
    "            onClick={() => router.push(`/projects/${projectId}/confirm`)}\n"
    '            disabled={!parsedPlan}\n'
    '            className="bg-orange-600 text-white px-6 py-2 rounded-lg hover:bg-orange-700 disabled:opacity-50"\n'
    "          >\n"
    "            View & Confirm Plan\n"
    "          </button>\n"
    "        </div>\n\n"
    "      </div>\n\n"
    "      {/* Parsed Plan Preview */}\n"
    "      {parsedPlan && parsedPlan.data && (\n"
    '        <div className="mt-6 border rounded-lg p-6 bg-white">\n'
    '          <h2 className="text-lg font-semibold mb-3">Parsed Plan Data</h2>\n'
    '          <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-4">\n'
    '            <div className="bg-gray-50 p-3 rounded">\n'
    '              <p className="text-sm text-gray-500">Rooms</p>\n'
    '              <p className="text-2xl font-bold">{parsedPlan.data.rooms.length}</p>\n'
    "            </div>\n"
    '            <div className="bg-gray-50 p-3 rounded">\n'
    '              <p className="text-sm text-gray-500">Walls</p>\n'
    '              <p className="text-2xl font-bold">{parsedPlan.data.walls.length}</p>\n'
    "            </div>\n"
    '            <div className="bg-gray-50 p-3 rounded">\n'
    '              <p className="text-sm text-gray-500">Doors</p>\n'
    '              <p className="text-2xl font-bold">{parsedPlan.data.doors.length}</p>\n'
    "            </div>\n"
    '            <div className="bg-gray-50 p-3 rounded">\n'
    '              <p className="text-sm text-gray-500">Windows</p>\n'
    '              <p className="text-2xl font-bold">{parsedPlan.data.windows.length}</p>\n'
    "            </div>\n"
    "          </div>\n\n"
    '          <h3 className="font-semibold mb-2">Rooms:</h3>\n'
    '          <div className="space-y-1">\n'
    "            {parsedPlan.data.rooms.map((room: any) => (\n"
    '              <div key={room.id} className="flex justify-between bg-gray-50 px-3 py-2 rounded text-sm">\n'
    "                <span>{room.label} ({room.type})</span>\n"
    "                <span>{room.area_sqm} m2</span>\n"
    "              </div>\n"
    "            ))}\n"
    "          </div>\n"
    "        </div>\n"
    "      )}\n"
    "    </div>\n"
    "  );\n"
    "}\n"
)

# ─── Подтверждение плана /projects/[id]/confirm ───
files["src/app/projects/[id]/confirm/page.tsx"] = (
    '"use client";\n\n'
    'import { useEffect, useState } from "react";\n'
    'import { useParams, useRouter } from "next/navigation";\n'
    'import { getParsedPlan, confirmParsedPlan } from "@/lib/api";\n'
    'import { ParsedPlan } from "@/lib/types";\n\n'
    "export default function ConfirmPlanPage() {\n"
    "  const params = useParams();\n"
    "  const router = useRouter();\n"
    "  const projectId = params.id as string;\n\n"
    "  const [parsedPlan, setParsedPlan] = useState<ParsedPlan | null>(null);\n"
    "  const [loading, setLoading] = useState(true);\n"
    "  const [confirming, setConfirming] = useState(false);\n\n"
    "  useEffect(() => {\n"
    "    const fetch = async () => {\n"
    "      try {\n"
    "        const data = await getParsedPlan(projectId);\n"
    "        setParsedPlan(data);\n"
    "      } catch (err) {\n"
    '        console.error("No parsed plan found");\n'
    "      } finally {\n"
    "        setLoading(false);\n"
    "      }\n"
    "    };\n"
    "    fetch();\n"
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
    '  if (loading) return <p className="text-gray-500">Loading parsed plan...</p>;\n'
    '  if (!parsedPlan) return <p className="text-red-500">No parsed plan found. Go back and parse first.</p>;\n\n'
    "  const data = parsedPlan.data;\n\n"
    "  return (\n"
    "    <div>\n"
    '      <div className="flex items-center justify-between mb-6">\n'
    '        <h1 className="text-2xl font-bold">Confirm Parsed Plan</h1>\n'
    '        <div className="flex gap-3">\n'
    "          <button\n"
    "            onClick={() => router.back()}\n"
    '            className="border px-4 py-2 rounded-lg hover:bg-gray-50"\n'
    "          >\n"
    "            Back\n"
    "          </button>\n"
    "          <button\n"
    "            onClick={handleConfirm}\n"
    "            disabled={confirming || parsedPlan.is_confirmed}\n"
    '            className="bg-green-600 text-white px-6 py-2 rounded-lg hover:bg-green-700 disabled:opacity-50"\n'
    "          >\n"
    '            {parsedPlan.is_confirmed ? "Already Confirmed" : confirming ? "Confirming..." : "Confirm Plan"}\n'
    "          </button>\n"
    "        </div>\n"
    "      </div>\n\n"
    "      {/* Plan visualization */}\n"
    "      {data && (\n"
    '        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">\n\n'
    "          {/* Canvas */}\n"
    '          <div className="border rounded-lg p-4 bg-white">\n'
    '            <h2 className="font-semibold mb-3">Floor Plan Preview</h2>\n'
    '            <svg viewBox="0 0 1000 850" className="w-full border rounded bg-gray-50">\n'
    "              {/* Rooms */}\n"
    "              {data.rooms.map((room: any) => {\n"
    "                const xs = room.polygon.map((p: number[]) => p[0]);\n"
    "                const ys = room.polygon.map((p: number[]) => p[1]);\n"
    "                const minX = Math.min(...xs);\n"
    "                const minY = Math.min(...ys);\n"
    "                const w = Math.max(...xs) - minX;\n"
    "                const h = Math.max(...ys) - minY;\n\n"
    '                const colors: Record<string, string> = {\n'
    '                  living_room: "#DBEAFE",\n'
    '                  kitchen: "#FEF3C7",\n'
    '                  bedroom: "#E0E7FF",\n'
    '                  bathroom: "#D1FAE5",\n'
    '                  corridor: "#F3F4F6",\n'
    "                };\n\n"
    "                return (\n"
    '                  <g key={room.id}>\n'
    "                    <rect\n"
    "                      x={minX + 50}\n"
    "                      y={minY + 50}\n"
    "                      width={w}\n"
    "                      height={h}\n"
    '                      fill={colors[room.type] || "#F9FAFB"}\n'
    '                      stroke="#6B7280"\n'
    '                      strokeWidth="2"\n'
    "                    />\n"
    "                    <text\n"
    "                      x={minX + 50 + w / 2}\n"
    "                      y={minY + 50 + h / 2}\n"
    '                      textAnchor="middle"\n'
    '                      fontSize="14"\n'
    '                      fill="#374151"\n'
    '                      fontWeight="bold"\n'
    "                    >\n"
    "                      {room.label}\n"
    "                    </text>\n"
    "                    <text\n"
    "                      x={minX + 50 + w / 2}\n"
    "                      y={minY + 50 + h / 2 + 18}\n"
    '                      textAnchor="middle"\n'
    '                      fontSize="11"\n'
    '                      fill="#6B7280"\n'
    "                    >\n"
    '                      {room.area_sqm} m\\u00B2\n'
    "                    </text>\n"
    "                  </g>\n"
    "                );\n"
    "              })}\n\n"
    "              {/* Doors */}\n"
    "              {data.doors.map((door: any) => (\n"
    "                <circle\n"
    "                  key={door.id}\n"
    "                  cx={door.position[0] + 50}\n"
    "                  cy={door.position[1] + 50}\n"
    "                  r={8}\n"
    '                  fill="#EF4444"\n'
    '                  stroke="#fff"\n'
    '                  strokeWidth="2"\n'
    "                />\n"
    "              ))}\n\n"
    "              {/* Windows */}\n"
    "              {data.windows.map((win: any) => (\n"
    "                <rect\n"
    "                  key={win.id}\n"
    "                  x={win.position[0] + 50 - win.width / 2}\n"
    "                  y={win.position[1] + 50 - 4}\n"
    "                  width={win.width}\n"
    "                  height={8}\n"
    '                  fill="#3B82F6"\n'
    '                  rx="2"\n'
    "                />\n"
    "              ))}\n"
    "            </svg>\n\n"
    '            <div className="flex gap-4 mt-3 text-xs text-gray-500">\n'
    '              <span className="flex items-center gap-1">\n'
    '                <span className="w-3 h-3 rounded-full bg-red-500 inline-block"></span> Doors\n'
    "              </span>\n"
    '              <span className="flex items-center gap-1">\n'
    '                <span className="w-3 h-3 rounded bg-blue-500 inline-block"></span> Windows\n'
    "              </span>\n"
    "            </div>\n"
    "          </div>\n\n"
    "          {/* Data */}\n"
    '          <div className="border rounded-lg p-4 bg-white">\n'
    '            <h2 className="font-semibold mb-3">Details</h2>\n\n'
    '            <h3 className="text-sm font-medium text-gray-600 mb-2">Rooms ({data.rooms.length})</h3>\n'
    '            <div className="space-y-1 mb-4">\n'
    "              {data.rooms.map((room: any) => (\n"
    '                <div key={room.id} className="flex justify-between bg-gray-50 px-3 py-2 rounded text-sm">\n'
    "                  <span>{room.label}</span>\n"
    "                  <span>{room.area_sqm} m2</span>\n"
    "                </div>\n"
    "              ))}\n"
    "            </div>\n\n"
    '            <h3 className="text-sm font-medium text-gray-600 mb-2">Walls ({data.walls.length})</h3>\n'
    '            <p className="text-sm text-gray-500 mb-4">{data.walls.length} wall segments detected</p>\n\n'
    '            <h3 className="text-sm font-medium text-gray-600 mb-2">Doors ({data.doors.length})</h3>\n'
    '            <p className="text-sm text-gray-500 mb-4">{data.doors.length} doors detected</p>\n\n'
    '            <h3 className="text-sm font-medium text-gray-600 mb-2">Windows ({data.windows.length})</h3>\n'
    '            <p className="text-sm text-gray-500 mb-4">{data.windows.length} windows detected</p>\n\n'
    "            {data.scale && (\n"
    "              <div>\n"
    '                <h3 className="text-sm font-medium text-gray-600 mb-2">Scale</h3>\n'
    '                <p className="text-sm text-gray-500">\n'
    "                  {data.scale.pixels_per_meter} px/m\n"
    '                  {data.scale.estimated && " (estimated)"}\n'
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
def create_structure():
    print("=" * 50)
    print("  CREATING FRONTEND FILES")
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
    print(f"  DONE! {len(files)} files created")
    print("=" * 50)
    print()
    print("  Next:")
    print("    cd apps/frontend")
    print("    npm run dev")
    print("    Open http://localhost:3000")


if __name__ == "__main__":
    create_structure()