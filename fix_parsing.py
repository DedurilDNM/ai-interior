import os

BASE_DIR = "."
files = {}

# ============================================================
# 1. PIPELINE — добавляем нормализацию координат
# ============================================================

files["apps/backend/app/parsing/pipeline.py"] = (
    "import logging\n"
    "from typing import Optional, List\n\n"
    "from app.parsing.preprocessor import Preprocessor\n"
    "from app.parsing.wall_detector import WallDetector\n"
    "from app.parsing.room_detector import RoomDetector\n"
    "from app.parsing.door_window_detector import DoorWindowDetector\n"
    "from app.parsing.ocr_extractor import OCRExtractor\n"
    "from app.parsing.scale_estimator import ScaleEstimator\n\n"
    "logger = logging.getLogger(__name__)\n\n"
    "# Target coordinate space for frontend SVG\n"
    "TARGET_WIDTH = 900\n"
    "TARGET_HEIGHT = 750\n"
    "PADDING = 50\n\n\n"
    "class ParsingPipeline:\n"
    "    def __init__(self):\n"
    "        self.preprocessor = Preprocessor()\n"
    "        self.wall_detector = WallDetector()\n"
    "        self.room_detector = RoomDetector()\n"
    "        self.door_window_detector = DoorWindowDetector()\n"
    "        self.ocr_extractor = OCRExtractor()\n"
    "        self.scale_estimator = ScaleEstimator()\n\n"
    "    def run(self, file_path: str, progress_callback=None) -> dict:\n"
    '        logger.info(f"Starting parsing pipeline for: {file_path}")\n\n'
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
    "        # Generate labels from rooms if OCR found nothing\n"
    "        if not labels and rooms:\n"
    "            for room in rooms:\n"
    '                polygon = room.get("polygon", [])\n'
    "                if polygon:\n"
    "                    cx = sum(p[0] for p in polygon) // len(polygon)\n"
    "                    cy = sum(p[1] for p in polygon) // len(polygon)\n"
    "                    labels.append({\n"
    '                        "text": room["label"],\n'
    '                        "position": [cx, cy],\n'
    "                    })\n\n"
    "        # Step 6: Scale estimation\n"
    "        if progress_callback:\n"
    '            progress_callback("estimating_scale", 90)\n'
    "        scale = self.scale_estimator.estimate(preprocessed, labels, rooms)\n\n"
    "        # Step 7: NORMALIZE all coordinates to fit frontend SVG\n"
    "        if progress_callback:\n"
    '            progress_callback("normalizing", 95)\n'
    "        walls, rooms, doors, windows, labels = self._normalize(\n"
    "            walls, rooms, doors, windows, labels,\n"
    '            preprocessed["processed_size"]\n'
    "        )\n\n"
    "        # Recalculate areas with scale\n"
    "        if scale and rooms:\n"
    "            # After normalization, recalculate areas based on normalized coords\n"
    "            # Scale pixels_per_meter also needs adjustment\n"
    '            orig_w = preprocessed["processed_size"][0]\n'
    "            norm_scale = TARGET_WIDTH / orig_w\n"
    '            adjusted_ppm = scale["pixels_per_meter"] * norm_scale\n'
    "            for room in rooms:\n"
    '                polygon = room["polygon"]\n'
    "                area_px = self._polygon_area(polygon)\n"
    '                room["area_sqm"] = round(area_px / (adjusted_ppm ** 2), 1)\n'
    "                # Ensure minimum area\n"
    '                if room["area_sqm"] < 1:\n'
    '                    room["area_sqm"] = round(area_px / 10000, 1)\n'
    '            scale["pixels_per_meter"] = round(adjusted_ppm, 1)\n\n'
    "        result = {\n"
    '            "rooms": rooms,\n'
    '            "walls": walls,\n'
    '            "doors": doors,\n'
    '            "windows": windows,\n'
    '            "labels": labels,\n'
    '            "scale": scale,\n'
    "        }\n\n"
    '        logger.info(f"Parsing complete: {len(rooms)} rooms, {len(walls)} walls, "\n'
    '                    f"{len(doors)} doors, {len(windows)} windows")\n\n'
    "        return result\n\n"
    "    def _normalize(self, walls, rooms, doors, windows, labels, processed_size):\n"
    '        \"\"\"Normalize all coordinates to fit TARGET_WIDTH x TARGET_HEIGHT.\"\"\"\n'
    "        proc_w, proc_h = processed_size\n\n"
    "        # Collect all coordinates to find bounds\n"
    "        all_x = []\n"
    "        all_y = []\n\n"
    "        for w in walls:\n"
    '            all_x.extend([w["start"][0], w["end"][0]])\n'
    '            all_y.extend([w["start"][1], w["end"][1]])\n'
    "        for r in rooms:\n"
    '            for p in r["polygon"]:\n'
    "                all_x.append(p[0])\n"
    "                all_y.append(p[1])\n"
    "        for d in doors:\n"
    '            all_x.append(d["position"][0])\n'
    '            all_y.append(d["position"][1])\n'
    "        for w in windows:\n"
    '            all_x.append(w["position"][0])\n'
    '            all_y.append(w["position"][1])\n\n'
    "        if not all_x or not all_y:\n"
    "            return walls, rooms, doors, windows, labels\n\n"
    "        min_x, max_x = min(all_x), max(all_x)\n"
    "        min_y, max_y = min(all_y), max(all_y)\n"
    "        src_w = max_x - min_x if max_x > min_x else 1\n"
    "        src_h = max_y - min_y if max_y > min_y else 1\n\n"
    "        # Scale to fit target, keeping aspect ratio\n"
    "        scale_x = TARGET_WIDTH / src_w\n"
    "        scale_y = TARGET_HEIGHT / src_h\n"
    "        scale = min(scale_x, scale_y)\n\n"
    "        def transform(x, y):\n"
    "            nx = int((x - min_x) * scale + PADDING)\n"
    "            ny = int((y - min_y) * scale + PADDING)\n"
    "            return nx, ny\n\n"
    "        # Transform walls\n"
    "        for w in walls:\n"
    '            sx, sy = transform(w["start"][0], w["start"][1])\n'
    '            ex, ey = transform(w["end"][0], w["end"][1])\n'
    '            w["start"] = [sx, sy]\n'
    '            w["end"] = [ex, ey]\n\n'
    "        # Transform rooms\n"
    "        for r in rooms:\n"
    "            new_poly = []\n"
    '            for p in r["polygon"]:\n'
    "                nx, ny = transform(p[0], p[1])\n"
    "                new_poly.append([nx, ny])\n"
    '            r["polygon"] = new_poly\n\n'
    "        # Transform doors\n"
    "        for d in doors:\n"
    '            dx, dy = transform(d["position"][0], d["position"][1])\n'
    '            d["position"] = [dx, dy]\n'
    '            d["width"] = max(int(d["width"] * scale), 10)\n\n'
    "        # Transform windows\n"
    "        for w in windows:\n"
    '            wx, wy = transform(w["position"][0], w["position"][1])\n'
    '            w["position"] = [wx, wy]\n'
    '            w["width"] = max(int(w["width"] * scale), 10)\n\n'
    "        # Transform labels\n"
    "        for l in labels:\n"
    '            lx, ly = transform(l["position"][0], l["position"][1])\n'
    '            l["position"] = [lx, ly]\n\n'
    '        logger.info(f"Normalized: src({src_w}x{src_h}) -> target({TARGET_WIDTH}x{TARGET_HEIGHT}), scale={scale:.2f}")\n\n'
    "        return walls, rooms, doors, windows, labels\n\n"
    "    def _polygon_area(self, polygon):\n"
    '        \"\"\"Calculate polygon area using Shoelace formula.\"\"\"\n'
    "        n = len(polygon)\n"
    "        if n < 3:\n"
    "            return 0\n"
    "        area = 0\n"
    "        for i in range(n):\n"
    "            j = (i + 1) % n\n"
    "            area += polygon[i][0] * polygon[j][1]\n"
    "            area -= polygon[j][0] * polygon[i][1]\n"
    "        return abs(area) / 2\n\n\n"
    "parsing_pipeline = ParsingPipeline()\n"
)

# ============================================================
# 2. CONFIRM PAGE — динамический SVG viewBox + стены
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
    "        if (uploadsData.items.length > 0) setLatestUpload(uploadsData.items[0]);\n"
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
    '  if (!parsedPlan) return <p className="text-red-500 p-8">No parsed plan found.</p>;\n\n'
    "  const data = parsedPlan.data;\n\n"
    "  // Calculate dynamic viewBox from data\n"
    "  const calcViewBox = () => {\n"
    "    if (!data) return \"0 0 1000 850\";\n"
    "    let allX: number[] = [];\n"
    "    let allY: number[] = [];\n"
    "    data.rooms.forEach((r: any) => {\n"
    "      r.polygon.forEach((p: number[]) => { allX.push(p[0]); allY.push(p[1]); });\n"
    "    });\n"
    "    data.walls.forEach((w: any) => {\n"
    "      allX.push(w.start[0], w.end[0]);\n"
    "      allY.push(w.start[1], w.end[1]);\n"
    "    });\n"
    "    data.doors.forEach((d: any) => { allX.push(d.position[0]); allY.push(d.position[1]); });\n"
    "    data.windows.forEach((w: any) => { allX.push(w.position[0]); allY.push(w.position[1]); });\n"
    "    if (allX.length === 0) return \"0 0 1000 850\";\n"
    "    const pad = 30;\n"
    "    const minX = Math.min(...allX) - pad;\n"
    "    const minY = Math.min(...allY) - pad;\n"
    "    const maxX = Math.max(...allX) + pad;\n"
    "    const maxY = Math.max(...allY) + pad;\n"
    "    return `${minX} ${minY} ${maxX - minX} ${maxY - minY}`;\n"
    "  };\n\n"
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
    "            Version {parsedPlan.version} | \n"
    "            {parsedPlan.is_confirmed ? \" Confirmed\" : \" Not confirmed\"}\n"
    "          </p>\n"
    "        </div>\n"
    '        <div className="flex gap-3">\n'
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
    '            <svg viewBox={calcViewBox()} className="w-full border rounded bg-gray-50" style={{minHeight: "300px"}}>\n\n'
    "              {/* Walls - draw first as lines */}\n"
    "              {data.walls.map((wall: any) => (\n"
    "                <line\n"
    "                  key={wall.id}\n"
    "                  x1={wall.start[0]}\n"
    "                  y1={wall.start[1]}\n"
    "                  x2={wall.end[0]}\n"
    "                  y2={wall.end[1]}\n"
    '                  stroke="#374151"\n'
    "                  strokeWidth={wall.thickness || 6}\n"
    '                  strokeLinecap="round"\n'
    "                />\n"
    "              ))}\n\n"
    "              {/* Rooms - colored areas */}\n"
    "              {data.rooms.map((room: any) => {\n"
    "                const points = room.polygon.map((p: number[]) => `${p[0]},${p[1]}`).join(\" \");\n"
    "                const xs = room.polygon.map((p: number[]) => p[0]);\n"
    "                const ys = room.polygon.map((p: number[]) => p[1]);\n"
    "                const cx = xs.reduce((a: number, b: number) => a + b, 0) / xs.length;\n"
    "                const cy = ys.reduce((a: number, b: number) => a + b, 0) / ys.length;\n"
    "                return (\n"
    '                  <g key={room.id}>\n'
    "                    <polygon\n"
    "                      points={points}\n"
    '                      fill={roomColors[room.type] || "#F0F0F0"}\n'
    '                      fillOpacity="0.6"\n'
    '                      stroke="#9CA3AF"\n'
    '                      strokeWidth="1"\n'
    "                    />\n"
    "                    <text\n"
    "                      x={cx}\n"
    "                      y={cy - 8}\n"
    '                      textAnchor="middle"\n'
    '                      fontSize="14"\n'
    '                      fill="#374151"\n'
    '                      fontWeight="bold"\n'
    "                    >\n"
    "                      {room.label}\n"
    "                    </text>\n"
    "                    <text\n"
    "                      x={cx}\n"
    "                      y={cy + 12}\n"
    '                      textAnchor="middle"\n'
    '                      fontSize="11"\n'
    '                      fill="#6B7280"\n'
    "                    >\n"
    "                      {room.area_sqm} m\\u00B2\n"
    "                    </text>\n"
    "                  </g>\n"
    "                );\n"
    "              })}\n\n"
    "              {/* Doors - red circles */}\n"
    "              {data.doors.map((d: any) => (\n"
    '                <g key={d.id}>\n'
    "                  <circle\n"
    "                    cx={d.position[0]}\n"
    "                    cy={d.position[1]}\n"
    "                    r={10}\n"
    '                    fill="#EF4444"\n'
    '                    stroke="#fff"\n'
    '                    strokeWidth="2"\n'
    "                  />\n"
    '                  <text x={d.position[0]} y={d.position[1] + 22}\n'
    '                    textAnchor="middle" fontSize="9" fill="#EF4444">\n'
    "                    door\n"
    "                  </text>\n"
    "                </g>\n"
    "              ))}\n\n"
    "              {/* Windows - blue rectangles */}\n"
    "              {data.windows.map((w: any) => (\n"
    '                <g key={w.id}>\n'
    "                  <rect\n"
    "                    x={w.position[0] - w.width / 2}\n"
    "                    y={w.position[1] - 5}\n"
    "                    width={w.width}\n"
    "                    height={10}\n"
    '                    fill="#3B82F6"\n'
    '                    rx="2"\n'
    "                  />\n"
    '                  <text x={w.position[0]} y={w.position[1] + 18}\n'
    '                    textAnchor="middle" fontSize="9" fill="#3B82F6">\n'
    "                    window\n"
    "                  </text>\n"
    "                </g>\n"
    "              ))}\n\n"
    "            </svg>\n\n"
    "            {/* Legend */}\n"
    '            <div className="flex gap-4 mt-3 text-xs text-gray-500">\n'
    '              <span className="flex items-center gap-1">\n'
    '                <span className="w-3 h-0.5 bg-gray-700 inline-block"></span> Walls\n'
    "              </span>\n"
    '              <span className="flex items-center gap-1">\n'
    '                <span className="w-3 h-3 rounded-full bg-red-500 inline-block"></span> Doors\n'
    "              </span>\n"
    '              <span className="flex items-center gap-1">\n'
    '                <span className="w-3 h-3 rounded bg-blue-500 inline-block"></span> Windows\n'
    "              </span>\n"
    "            </div>\n"
    "          </div>\n\n"
    "          {/* Details panel */}\n"
    '          <div className="border rounded-lg p-4 bg-white">\n'
    '            <h2 className="font-semibold mb-3">Detection Results</h2>\n\n'
    "            {/* Counts */}\n"
    '            <div className="grid grid-cols-2 gap-2 mb-4">\n'
    "              {[\n"
    '                ["Rooms", data.rooms.length, "bg-purple-50 text-purple-700"],\n'
    '                ["Walls", data.walls.length, "bg-gray-100 text-gray-700"],\n'
    '                ["Doors", data.doors.length, "bg-red-50 text-red-700"],\n'
    '                ["Windows", data.windows.length, "bg-blue-50 text-blue-700"],\n'
    "              ].map(([label, count, color]) => (\n"
    "                <div key={label as string} className={`p-3 rounded text-center ${color}`}>\n"
    '                  <p className="text-2xl font-bold">{count}</p>\n'
    '                  <p className="text-xs">{label}</p>\n'
    "                </div>\n"
    "              ))}\n"
    "            </div>\n\n"
    "            {/* Rooms list */}\n"
    '            <h3 className="text-sm font-medium text-gray-600 mb-2">Rooms</h3>\n'
    "            {data.rooms.length === 0 ? (\n"
    '              <p className="text-sm text-gray-400 mb-4">No rooms detected</p>\n'
    "            ) : (\n"
    '              <div className="space-y-1 mb-4">\n'
    "                {data.rooms.map((room: any) => (\n"
    '                  <div key={room.id} className="flex justify-between bg-gray-50 px-3 py-2 rounded text-sm">\n'
    "                    <div>\n"
    '                      <span className="font-medium">{room.label}</span>\n'
    '                      <span className="text-gray-400 ml-2 text-xs">{room.type}</span>\n'
    "                    </div>\n"
    "                    <span>{room.area_sqm} m\\u00B2</span>\n"
    "                  </div>\n"
    "                ))}\n"
    "              </div>\n"
    "            )}\n\n"
    "            {/* Total area */}\n"
    "            {data.rooms.length > 0 && (\n"
    '              <div className="bg-blue-50 px-3 py-2 rounded flex justify-between text-sm font-medium mb-4">\n'
    "                <span>Total Area</span>\n"
    "                <span>\n"
    "                  {data.rooms.reduce((sum: number, r: any) => sum + (r.area_sqm || 0), 0).toFixed(1)} m\\u00B2\n"
    "                </span>\n"
    "              </div>\n"
    "            )}\n\n"
    "            {/* Walls */}\n"
    '            <h3 className="text-sm font-medium text-gray-600 mb-2">Walls</h3>\n'
    '            <p className="text-sm text-gray-500 mb-4">\n'
    "              {data.walls.length} wall segments detected\n"
    "            </p>\n\n"
    "            {/* Doors */}\n"
    '            <h3 className="text-sm font-medium text-gray-600 mb-2">Doors</h3>\n'
    "            {data.doors.length === 0 ? (\n"
    '              <p className="text-sm text-gray-400 mb-4">No doors detected</p>\n'
    "            ) : (\n"
    '              <div className="space-y-1 mb-4">\n'
    "                {data.doors.map((d: any) => (\n"
    '                  <div key={d.id} className="text-sm text-gray-500 bg-gray-50 px-3 py-1 rounded">\n'
    "                    {d.id} — width: {d.width}px at ({d.position[0]}, {d.position[1]})\n"
    "                  </div>\n"
    "                ))}\n"
    "              </div>\n"
    "            )}\n\n"
    "            {/* Windows */}\n"
    '            <h3 className="text-sm font-medium text-gray-600 mb-2">Windows</h3>\n'
    "            {data.windows.length === 0 ? (\n"
    '              <p className="text-sm text-gray-400 mb-4">No windows detected</p>\n'
    "            ) : (\n"
    '              <div className="space-y-1 mb-4">\n'
    "                {data.windows.map((w: any) => (\n"
    '                  <div key={w.id} className="text-sm text-gray-500 bg-gray-50 px-3 py-1 rounded">\n'
    "                    {w.id} — width: {w.width}px at ({w.position[0]}, {w.position[1]})\n"
    "                  </div>\n"
    "                ))}\n"
    "              </div>\n"
    "            )}\n\n"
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
# 3. PROJECT PAGE — тоже обновляем SVG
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
    "      setUploads(uploadsData.items);\n"
    "      try {\n"
    "        const parsed = await getParsedPlan(projectId);\n"
    "        setParsedPlan(parsed);\n"
    "      } catch {}\n"
    "    } catch (err) {\n"
    '      console.error("Failed to fetch", err);\n'
    "    } finally {\n"
    "      setLoading(false);\n"
    "    }\n"
    "  };\n\n"
    "  useEffect(() => { fetchAll(); }, [projectId]);\n\n"
    "  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {\n"
    "    const file = e.target.files?.[0];\n"
    "    if (!file) return;\n"
    "    setUploading(true);\n"
    '    setMessage("");\n'
    "    try {\n"
    "      await uploadPlan(projectId, file);\n"
    '      setMessage("File uploaded!");\n'
    "      fetchAll();\n"
    '    } catch { setMessage("Upload failed!"); }\n'
    "    finally { setUploading(false); }\n"
    "  };\n\n"
    "  const handleParse = async () => {\n"
    "    setParsing(true);\n"
    '    setMessage("");\n'
    "    try {\n"
    "      await startParsing(projectId);\n"
    '      setMessage("Parsing completed!");\n'
    "      fetchAll();\n"
    '    } catch { setMessage("Parsing failed!"); }\n'
    "    finally { setParsing(false); }\n"
    "  };\n\n"
    '  if (loading) return <p className="text-gray-500">Loading...</p>;\n'
    '  if (!project) return <p className="text-red-500">Project not found</p>;\n\n'
    "  const latestUpload = uploads.length > 0 ? uploads[0] : null;\n"
    "  const canParse = latestUpload !== null;\n"
    "  const canConfirm = parsedPlan !== null;\n\n"
    "  return (\n"
    "    <div>\n"
    '      <div className="mb-6">\n'
    "        <button onClick={() => router.push(\"/projects\")}\n"
    '          className="text-sm text-blue-600 hover:underline mb-1">&larr; Back to projects</button>\n'
    '        <h1 className="text-2xl font-bold">{project.name}</h1>\n'
    '        <div className="flex items-center gap-3 mt-2">\n'
    "          <span className={`px-2 py-1 rounded text-xs font-medium ${\n"
    '            STATUS_COLORS[project.status] || "bg-gray-200"\n'
    "          }`}>{project.status}</span>\n"
    '          <span className="text-sm text-gray-500">{project.style_id}</span>\n'
    "        </div>\n"
    "      </div>\n\n"
    "      {message && (\n"
    '        <div className="mb-4 p-3 bg-blue-50 text-blue-800 rounded-lg">{message}</div>\n'
    "      )}\n\n"
    "      {/* Progress */}\n"
    '      <div className="flex items-center gap-2 mb-8">\n'
    "        {[\"upload\", \"parse\", \"confirm\"].map((step, i) => {\n"
    "          const done = (step === \"upload\" && latestUpload) ||\n"
    "            (step === \"parse\" && parsedPlan) ||\n"
    "            (step === \"confirm\" && parsedPlan?.is_confirmed);\n"
    "          return (\n"
    "            <div key={step} className=\"flex items-center gap-2\">\n"
    "              <div className={`w-8 h-8 rounded-full flex items-center justify-center text-sm font-bold ${\n"
    '                done ? "bg-green-500 text-white" : "bg-gray-200 text-gray-500"}`}>{i + 1}</div>\n'
    '              <span className={`text-sm ${done ? "text-green-700 font-medium" : "text-gray-400"}`}>\n'
    "                {step.charAt(0).toUpperCase() + step.slice(1)}</span>\n"
    "              {i < 2 && <div className={`w-12 h-0.5 ${\n"
    '                done ? "bg-green-500" : "bg-gray-200"}`} />}\n'
    "            </div>\n"
    "          );\n"
    "        })}\n"
    "      </div>\n\n"
    '      <div className="grid gap-4">\n'
    "        {/* Step 1 */}\n"
    '        <div className="border rounded-lg p-6 bg-white">\n'
    '          <h2 className="text-lg font-semibold mb-3">Step 1: Upload Plan</h2>\n'
    "          <input type=\"file\" accept=\".png,.jpg,.jpeg,.pdf\" onChange={handleUpload} disabled={uploading}\n"
    '            className="block w-full text-sm text-gray-500 file:mr-4 file:py-2 file:px-4 file:rounded-lg file:border-0 file:bg-blue-50 file:text-blue-700" />\n'
    "          {uploading && <p className=\"text-sm text-blue-600 mt-2\">Uploading...</p>}\n"
    "          {latestUpload && (\n"
    '            <div className="mt-4 p-3 bg-green-50 rounded-lg">\n'
    '              <p className="text-sm text-green-800 font-medium">Uploaded: {latestUpload.original_filename}</p>\n'
    '              <p className="text-xs text-green-600">Size: {(latestUpload.file_size / 1024).toFixed(1)} KB</p>\n'
    "              {latestUpload.file_type !== \"pdf\" && (\n"
    "                <img src={getUploadFileUrl(projectId, latestUpload.id)} alt=\"Plan\"\n"
    '                  className="mt-3 max-h-48 rounded border" />\n'
    "              )}\n"
    "            </div>\n"
    "          )}\n"
    "        </div>\n\n"
    "        {/* Step 2 */}\n"
    '        <div className="border rounded-lg p-6 bg-white">\n'
    '          <h2 className="text-lg font-semibold mb-3">Step 2: Parse Plan</h2>\n'
    "          <button onClick={handleParse} disabled={parsing || !canParse}\n"
    '            className="bg-green-600 text-white px-6 py-2 rounded-lg hover:bg-green-700 disabled:opacity-50">\n'
    "            {parsing ? \"Parsing...\" : \"Parse Plan\"}</button>\n"
    "          {parsedPlan && parsedPlan.data && (\n"
    '            <div className="mt-4 grid grid-cols-2 md:grid-cols-4 gap-3">\n'
    "              {[\n"
    "                [\"Rooms\", parsedPlan.data.rooms.length],\n"
    "                [\"Walls\", parsedPlan.data.walls.length],\n"
    "                [\"Doors\", parsedPlan.data.doors.length],\n"
    "                [\"Windows\", parsedPlan.data.windows.length],\n"
    "              ].map(([label, count]) => (\n"
    '                <div key={label as string} className="bg-gray-50 p-3 rounded text-center">\n'
    '                  <p className="text-2xl font-bold">{count}</p>\n'
    '                  <p className="text-xs text-gray-500">{label}</p>\n'
    "                </div>\n"
    "              ))}\n"
    "            </div>\n"
    "          )}\n"
    "        </div>\n\n"
    "        {/* Step 3 */}\n"
    '        <div className="border rounded-lg p-6 bg-white">\n'
    '          <h2 className="text-lg font-semibold mb-3">Step 3: Confirm Plan</h2>\n'
    "          <button onClick={() => router.push(`/projects/${projectId}/confirm`)}\n"
    "            disabled={!canConfirm}\n"
    '            className="bg-orange-600 text-white px-6 py-2 rounded-lg hover:bg-orange-700 disabled:opacity-50">\n'
    "            {parsedPlan?.is_confirmed ? \"View Confirmed Plan\" : \"View & Confirm Plan\"}</button>\n"
    "          {parsedPlan?.is_confirmed && (\n"
    '            <span className="ml-3 text-green-600 font-medium text-sm">Confirmed!</span>\n'
    "          )}\n"
    "        </div>\n\n"
    '        <div className="border rounded-lg p-6 bg-gray-50 opacity-60">\n'
    '          <h2 className="text-lg font-semibold mb-1 text-gray-400">Step 4: Generate Layout</h2>\n'
    '          <p className="text-sm text-gray-400">Coming soon</p>\n'
    "        </div>\n"
    '        <div className="border rounded-lg p-6 bg-gray-50 opacity-60">\n'
    '          <h2 className="text-lg font-semibold mb-1 text-gray-400">Step 5: View 3D</h2>\n'
    '          <p className="text-sm text-gray-400">Coming soon</p>\n'
    "        </div>\n"
    "      </div>\n"
    "    </div>\n"
    "  );\n"
    "}\n"
)

# ============================================================
def create():
    print("=" * 50)
    print("  FIX PARSING VISUALIZATION")
    print("=" * 50)
    for filepath, content in files.items():
        full_path = os.path.join(BASE_DIR, filepath)
        parent = os.path.dirname(full_path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(full_path, "w", encoding="utf-8") as f:
            f.write(content)
        print(f"  [OK] {full_path}")
    print(f"\n  DONE! {len(files)} files updated")

if __name__ == "__main__":
    create()