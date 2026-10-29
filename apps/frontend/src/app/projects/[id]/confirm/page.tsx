"use client";

import { useEffect, useState, useRef, useCallback } from "react";
import { useParams, useRouter } from "next/navigation";
import { getParsedPlan, saveParsedPlan, getUploads, getUploadFileUrl } from "@/lib/api";
import AiReviewPanel, { AiGhost, AiReview } from "@/components/AiReviewPanel";

const ROOM_TYPES = [
  { value: "living_room", label: "Living Room", color: "#DBEAFE" },
  { value: "bedroom", label: "Bedroom", color: "#E0E7FF" },
  { value: "kitchen", label: "Kitchen", color: "#FEF3C7" },
  { value: "bathroom", label: "Bathroom", color: "#D1FAE5" },
  { value: "corridor", label: "Corridor", color: "#F3F4F6" },
  { value: "balcony", label: "Balcony", color: "#FEE2E2" },
  { value: "storage", label: "Storage", color: "#E5E7EB" },
];

const ROOM_COLORS: Record<string, string> = {};
ROOM_TYPES.forEach((t) => { ROOM_COLORS[t.value] = t.color; });

interface RoomData {
  id: string;
  type: string;
  label: string;
  polygon: number[][];
  area_sqm: number;
}

interface WallData {
  id: string;
  start: number[];
  end: number[];
  thickness: number;
}

interface DoorData {
  id: string;
  position: number[];
  width: number;
}

interface WindowData {
  id: string;
  position: number[];
  width: number;
}

type EditMode = "select" | "draw_room" | "draw_wall" | "delete_wall";

export default function ConfirmPlanPage() {
  const params = useParams();
  const router = useRouter();
  const projectId = params.id as string;
  const svgRef = useRef<SVGSVGElement>(null);

  const [parsedPlan, setParsedPlan] = useState<any>(null);
  const [rooms, setRooms] = useState<RoomData[]>([]);
  const [walls, setWalls] = useState<WallData[]>([]);
  const [doors, setDoors] = useState<DoorData[]>([]);
  const [windows, setWindows] = useState<WindowData[]>([]);
  const [latestUpload, setLatestUpload] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [areaM2, setAreaM2] = useState<string>("");
  // След ИИ-судьи + решения пользователя по нему (уходит на сервер при сохранении)
  const [aiReview, setAiReview] = useState<AiReview | null>(null);
  const [aiGhost, setAiGhost] = useState<AiGhost | null>(null);

  // Edit state
  const [mode, setMode] = useState<EditMode>("select");
  const [drawStart, setDrawStart] = useState<{ x: number; y: number } | null>(null);
  const [drawCurrent, setDrawCurrent] = useState<{ x: number; y: number } | null>(null);
  const [newRoomType, setNewRoomType] = useState("bedroom");
  const [selectedRoom, setSelectedRoom] = useState<string | null>(null);
  const [selectedWall, setSelectedWall] = useState<string | null>(null);
  const [hoveredWall, setHoveredWall] = useState<string | null>(null);

  // Load data
  useEffect(() => {
    const load = async () => {
      try {
        const [parsed, uploadsData] = await Promise.all([
          getParsedPlan(projectId),
          getUploads(projectId),
        ]);
        setParsedPlan(parsed);
        if (parsed.data) {
          setRooms(parsed.data.rooms || []);
          setWalls(parsed.data.walls || []);
          setDoors(parsed.data.doors || []);
          setWindows(parsed.data.windows || []);
          setAiReview(parsed.data.ai_review || null);
        }
        if (uploadsData.items.length > 0) setLatestUpload(uploadsData.items[0]);
      } catch (err) {
        console.error("Load failed", err);
      } finally {
        setLoading(false);
      }
    };
    load();
  }, [projectId]);

  // Keyboard shortcuts
  useEffect(() => {
    const handleKey = (e: KeyboardEvent) => {
      if (e.key === "Delete" || e.key === "Backspace") {
        if (selectedWall) {
          deleteWall(selectedWall);
        } else if (selectedRoom) {
          deleteRoom(selectedRoom);
        }
      }
      if (e.key === "Escape") {
        setMode("select");
        setDrawStart(null);
        setDrawCurrent(null);
        setSelectedWall(null);
        setSelectedRoom(null);
      }
    };
    window.addEventListener("keydown", handleKey);
    return () => window.removeEventListener("keydown", handleKey);
  }, [selectedWall, selectedRoom]);

  // SVG coordinate helpers
  const getSvgPoint = (e: React.MouseEvent) => {
    const svg = svgRef.current;
    if (!svg) return { x: 0, y: 0 };
    const rect = svg.getBoundingClientRect();
    const vb = svg.viewBox.baseVal;
    const x = ((e.clientX - rect.left) / rect.width) * vb.width + vb.x;
    const y = ((e.clientY - rect.top) / rect.height) * vb.height + vb.y;
    return { x: Math.round(x), y: Math.round(y) };
  };

  // Snap to H/V
  const snapToHV = (start: { x: number; y: number }, end: { x: number; y: number }) => {
    const dx = Math.abs(end.x - start.x);
    const dy = Math.abs(end.y - start.y);
    if (dx > dy) {
      return { x: end.x, y: start.y }; // Horizontal
    } else {
      return { x: start.x, y: end.y }; // Vertical
    }
  };

  // SVG Click handler
  const handleSvgClick = (e: React.MouseEvent) => {
    const pt = getSvgPoint(e);

    if (mode === "draw_room") {
      if (!drawStart) {
        setDrawStart(pt);
        setDrawCurrent(pt);
      } else {
        const x1 = Math.min(drawStart.x, pt.x);
        const y1 = Math.min(drawStart.y, pt.y);
        const x2 = Math.max(drawStart.x, pt.x);
        const y2 = Math.max(drawStart.y, pt.y);
        if (x2 - x1 > 20 && y2 - y1 > 20) {
          const roomInfo = ROOM_TYPES.find((r) => r.value === newRoomType);
          const newRoom: RoomData = {
            id: `room_${Date.now()}`,
            type: newRoomType,
            label: roomInfo?.label || "Room",
            polygon: [[x1, y1], [x2, y1], [x2, y2], [x1, y2]],
            area_sqm: 0,
          };
          setRooms((prev) => [...prev, newRoom]);
        }
        setDrawStart(null);
        setDrawCurrent(null);
        setMode("select");
      }
    } else if (mode === "draw_wall") {
      if (!drawStart) {
        setDrawStart(pt);
        setDrawCurrent(pt);
      } else {
        const snapped = snapToHV(drawStart, pt);
        const length = Math.sqrt(
          Math.pow(snapped.x - drawStart.x, 2) + Math.pow(snapped.y - drawStart.y, 2)
        );
        if (length > 15) {
          const newWall: WallData = {
            id: `wall_${Date.now()}`,
            start: [drawStart.x, drawStart.y],
            end: [snapped.x, snapped.y],
            thickness: 5,
          };
          setWalls((prev) => [...prev, newWall]);
        }
        setDrawStart(null);
        setDrawCurrent(null);
      }
    } else if (mode === "delete_wall") {
      // Click near a wall to delete it
      const nearestWall = findNearestWall(pt);
      if (nearestWall) {
        deleteWall(nearestWall);
      }
    } else if (mode === "select") {
      setSelectedWall(null);
      setSelectedRoom(null);
    }
  };

  const handleSvgMove = (e: React.MouseEvent) => {
    const pt = getSvgPoint(e);
    if ((mode === "draw_room" || mode === "draw_wall") && drawStart) {
      if (mode === "draw_wall") {
        setDrawCurrent(snapToHV(drawStart, pt));
      } else {
        setDrawCurrent(pt);
      }
    }
    if (mode === "delete_wall" || mode === "select") {
      const nearest = findNearestWall(pt);
      setHoveredWall(nearest);
    }
  };

  // Find nearest wall to a point
  const findNearestWall = (pt: { x: number; y: number }): string | null => {
    let minDist = 15; // Click tolerance in SVG units
    let nearest: string | null = null;

    for (const w of walls) {
      const dist = pointToSegmentDist(
        pt.x, pt.y,
        w.start[0], w.start[1],
        w.end[0], w.end[1]
      );
      if (dist < minDist) {
        minDist = dist;
        nearest = w.id;
      }
    }
    return nearest;
  };

  // Point to line segment distance
  const pointToSegmentDist = (
    px: number, py: number,
    x1: number, y1: number,
    x2: number, y2: number
  ): number => {
    const dx = x2 - x1;
    const dy = y2 - y1;
    const len2 = dx * dx + dy * dy;
    if (len2 === 0) return Math.sqrt((px - x1) ** 2 + (py - y1) ** 2);
    let t = ((px - x1) * dx + (py - y1) * dy) / len2;
    t = Math.max(0, Math.min(1, t));
    const projX = x1 + t * dx;
    const projY = y1 + t * dy;
    return Math.sqrt((px - projX) ** 2 + (py - projY) ** 2);
  };

  // Wall operations
  const deleteWall = (id: string) => {
    setWalls((prev) => prev.filter((w) => w.id !== id));
    if (selectedWall === id) setSelectedWall(null);
    if (hoveredWall === id) setHoveredWall(null);
  };

  const selectWall = (id: string, e: React.MouseEvent) => {
    e.stopPropagation();
    if (mode === "delete_wall") {
      deleteWall(id);
    } else {
      setSelectedWall(id);
      setSelectedRoom(null);
    }
  };

  // Room operations
  const deleteRoom = (id: string) => {
    setRooms((prev) => prev.filter((r) => r.id !== id));
    if (selectedRoom === id) setSelectedRoom(null);
  };

  const updateRoomType = (id: string, type: string) => {
    const info = ROOM_TYPES.find((r) => r.value === type);
    setRooms((prev) =>
      prev.map((r) => (r.id === id ? { ...r, type, label: info?.label || "Room" } : r))
    );
  };

  const updateRoomLabel = (id: string, label: string) => {
    setRooms((prev) => prev.map((r) => (r.id === id ? { ...r, label } : r)));
  };

  // Save
  const handleSave = async (confirm: boolean) => {
    setSaving(true);
    try {
      const data = {
        rooms, walls, doors, windows,
        labels: rooms.map((r) => {
          const xs = r.polygon.map((p) => p[0]);
          const ys = r.polygon.map((p) => p[1]);
          return {
            text: r.label,
            position: [
              Math.round(xs.reduce((a, b) => a + b, 0) / xs.length),
              Math.round(ys.reduce((a, b) => a + b, 0) / ys.length),
            ],
          };
        }),
        scale: parsedPlan?.data?.scale || { pixels_per_meter: 100, unit: "m", estimated: true },
        ...(aiReview ? { ai_review: aiReview } : {}),
      };
      const area = areaM2 ? parseFloat(areaM2) : null;
      await saveParsedPlan(projectId, data, confirm, area);
      if (confirm) {
        alert("Plan confirmed!");
        router.push(`/projects/${projectId}`);
      } else {
        alert("Saved!");
      }
    } catch (err) {
      alert("Save failed!");
    } finally {
      setSaving(false);
    }
  };

  // Switch mode helper
  const switchMode = (newMode: EditMode) => {
    setMode(newMode);
    setDrawStart(null);
    setDrawCurrent(null);
    if (newMode !== "select") {
      setSelectedWall(null);
      setSelectedRoom(null);
    }
  };

  // ViewBox
  const calcViewBox = () => {
    const ax: number[] = [];
    const ay: number[] = [];
    walls.forEach((w) => { ax.push(w.start[0], w.end[0]); ay.push(w.start[1], w.end[1]); });
    rooms.forEach((r) => r.polygon.forEach((p) => { ax.push(p[0]); ay.push(p[1]); }));
    doors.forEach((d) => { ax.push(d.position[0]); ay.push(d.position[1]); });
    windows.forEach((w) => { ax.push(w.position[0]); ay.push(w.position[1]); });
    if (ax.length === 0) return "0 0 1000 850";
    const pad = 60;
    return `${Math.min(...ax) - pad} ${Math.min(...ay) - pad} ${Math.max(...ax) - Math.min(...ax) + pad * 2} ${Math.max(...ay) - Math.min(...ay) + pad * 2}`;
  };

  // Wall color helper
  const getWallColor = (wallId: string) => {
    if (selectedWall === wallId) return "#2563EB"; // blue
    if (hoveredWall === wallId && (mode === "delete_wall" || mode === "select")) return "#EF4444"; // red on hover in delete mode
    if (hoveredWall === wallId) return "#6366F1"; // indigo on hover
    return "#374151"; // default dark gray
  };

  const getWallWidth = (wall: WallData) => {
    const base = wall.thickness || 5;

    if (selectedWall === wall.id) return base + 3;
    if (hoveredWall === wall.id) return base + 2;
    return base;
};

  if (loading) return <p className="text-gray-500 p-8">Loading...</p>;
  if (!parsedPlan) return <p className="text-red-500 p-8">No parsed plan. Parse first.</p>;

  const cursorClass = {
    select: "cursor-default",
    draw_room: "cursor-crosshair",
    draw_wall: "cursor-crosshair",
    delete_wall: "cursor-pointer",
  }[mode];

  return (
    <div>
      {/* Header */}
      <div className="flex items-center justify-between mb-4">
        <div>
          <button
            onClick={() => router.push(`/projects/${projectId}`)}
            className="text-sm text-blue-600 hover:underline mb-1"
          >
            &larr; Back
          </button>
          <h1 className="text-2xl font-bold">Edit & Confirm Plan</h1>
          <p className="text-sm text-gray-500 mt-1">
            Edit walls, draw rooms, then confirm
          </p>
        </div>
        <div className="flex gap-2">
          <button
            onClick={() => handleSave(false)}
            disabled={saving}
            className="border px-4 py-2 rounded-lg hover:bg-gray-50 disabled:opacity-50"
          >
            Save Draft
          </button>
          <button
            onClick={() => handleSave(true)}
            disabled={saving}
            className="bg-green-600 text-white px-6 py-2 rounded-lg hover:bg-green-700 disabled:opacity-50"
          >
            {saving ? "Saving..." : "Confirm Plan"}
          </button>
        </div>
      </div>

      {/* Toolbar */}
      <div className="flex flex-wrap items-center gap-2 mb-4 p-3 bg-gray-100 rounded-lg">
        {/* Mode buttons */}
        <button
          onClick={() => switchMode("select")}
          className={`px-3 py-2 rounded-lg text-sm font-medium transition-colors ${
            mode === "select" ? "bg-gray-700 text-white" : "bg-white border hover:bg-gray-50"
          }`}
        >
          ↖ Select
        </button>

        <div className="w-px h-8 bg-gray-300" />

        <button
          onClick={() => switchMode("draw_wall")}
          className={`px-3 py-2 rounded-lg text-sm font-medium transition-colors ${
            mode === "draw_wall" ? "bg-blue-600 text-white" : "bg-white border hover:bg-gray-50"
          }`}
        >
          ✏️ Draw Wall
        </button>

        <button
          onClick={() => switchMode("delete_wall")}
          className={`px-3 py-2 rounded-lg text-sm font-medium transition-colors ${
            mode === "delete_wall" ? "bg-red-600 text-white" : "bg-white border hover:bg-gray-50"
          }`}
        >
          🗑️ Delete Wall
        </button>

        <div className="w-px h-8 bg-gray-300" />

        <button
          onClick={() => switchMode("draw_room")}
          className={`px-3 py-2 rounded-lg text-sm font-medium transition-colors ${
            mode === "draw_room" ? "bg-emerald-600 text-white" : "bg-white border hover:bg-gray-50"
          }`}
        >
          ▢ Draw Room
        </button>

        {mode === "draw_room" && (
          <select
            value={newRoomType}
            onChange={(e) => setNewRoomType(e.target.value)}
            className="border rounded px-2 py-1 text-sm"
          >
            {ROOM_TYPES.map((t) => (
              <option key={t.value} value={t.value}>{t.label}</option>
            ))}
          </select>
        )}

        {/* Selected wall actions */}
        {selectedWall && mode === "select" && (
          <>
            <div className="w-px h-8 bg-gray-300" />
            <span className="text-sm text-blue-600 font-medium">
              Wall selected: {selectedWall}
            </span>
            <button
              onClick={() => deleteWall(selectedWall)}
              className="px-3 py-1 bg-red-100 text-red-700 rounded text-sm hover:bg-red-200"
            >
              Delete Selected
            </button>
          </>
        )}

        {/* Mode hint */}
        <span className="ml-auto text-sm text-gray-500">
          {mode === "draw_wall" && !drawStart && "Click start point of wall"}
          {mode === "draw_wall" && drawStart && "Click end point (auto-snaps to H/V)"}
          {mode === "draw_room" && !drawStart && "Click first corner of room"}
          {mode === "draw_room" && drawStart && "Click second corner"}
          {mode === "delete_wall" && "Click on a wall to delete it"}
          {mode === "select" && `${walls.length} walls · ${rooms.length} rooms`}
        </span>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        {/* SVG Canvas */}
        <div className="lg:col-span-2 border rounded-lg p-3 bg-white">
          <svg
            ref={svgRef}
            viewBox={calcViewBox()}
            className={`w-full border rounded bg-gray-50 ${cursorClass}`}
            style={{ minHeight: "500px" }}
            onClick={handleSvgClick}
            onMouseMove={handleSvgMove}
          >
            {/* Rooms (behind walls) */}
            {rooms.map((room) => {
              const pts = room.polygon.map((p) => `${p[0]},${p[1]}`).join(" ");
              const xs = room.polygon.map((p) => p[0]);
              const ys = room.polygon.map((p) => p[1]);
              const cx = xs.reduce((a, b) => a + b, 0) / xs.length;
              const cy = ys.reduce((a, b) => a + b, 0) / ys.length;
              const isSelected = selectedRoom === room.id;
              return (
                <g
                  key={`room_${room.id}`}
                  onClick={(e) => {
                    e.stopPropagation();
                    if (mode === "select") {
                      setSelectedRoom(room.id);
                      setSelectedWall(null);
                    }
                  }}
                >
                  <polygon
                    points={pts}
                    fill={ROOM_COLORS[room.type] || "#F0F0F0"}
                    fillOpacity="0.5"
                    stroke={isSelected ? "#2563EB" : "#9CA3AF"}
                    strokeWidth={isSelected ? "3" : "1"}
                    strokeDasharray={isSelected ? "8,4" : "none"}
                  />
                  <text x={cx} y={cy - 6} textAnchor="middle" fontSize="13" fill="#374151"
                    fontWeight="bold" style={{ pointerEvents: "none" }}>
                    {room.label}
                  </text>
                  <text x={cx} y={cy + 12} textAnchor="middle" fontSize="10" fill="#6B7280"
                    style={{ pointerEvents: "none" }}>
                    {room.type}
                  </text>
                </g>
              );
            })}

            {/* Walls */}
            {walls.map((w) => (
              <g key={`wall_${w.id}`}>
                {/* Invisible wider line for easier clicking */}
                <line
                  x1={w.start[0]} y1={w.start[1]}
                  x2={w.end[0]} y2={w.end[1]}
                  stroke="transparent"
                  strokeWidth="20"
                  style={{ cursor: mode === "delete_wall" ? "pointer" : "default" }}
                  onClick={(e) => selectWall(w.id, e)}
                  onMouseEnter={() => setHoveredWall(w.id)}
                  onMouseLeave={() => setHoveredWall(null)}
                />
                {/* Visible wall line */}
                <line
                  x1={w.start[0]} y1={w.start[1]}
                  x2={w.end[0]} y2={w.end[1]}
                  stroke={getWallColor(w.id)}
                  strokeWidth={getWallWidth(w)}
                  strokeLinecap="butt"
                  strokeLinejoin="miter"
                  style={{ pointerEvents: "none", transition: "stroke 0.15s, stroke-width 0.15s" }}
                />
                {/* Selection dots */}
                {selectedWall === w.id && (
                  <>
                    <circle cx={w.start[0]} cy={w.start[1]} r="5"
                      fill="#2563EB" stroke="white" strokeWidth="2"
                      style={{ pointerEvents: "none" }} />
                    <circle cx={w.end[0]} cy={w.end[1]} r="5"
                      fill="#2563EB" stroke="white" strokeWidth="2"
                      style={{ pointerEvents: "none" }} />
                  </>
                )}
              </g>
            ))}

            {/* Doors */}
           {/* Doors */}
            {doors.map((d: any) => {
              const isH = d.is_horizontal !== false;
              const w = d.width || 30;
              return (
                <g key={`door_${d.id}`}>
                  {/* Door arc */}
                  {isH ? (
                    <>
                      <line
                        x1={d.position[0] - w/2} y1={d.position[1]}
                        x2={d.position[0] + w/2} y2={d.position[1]}
                        stroke="#EF4444" strokeWidth="3" strokeLinecap="round"
                      />
                      <path
                        d={`M ${d.position[0] - w/2} ${d.position[1]} A ${w/2} ${w/2} 0 0 1 ${d.position[0] + w/2} ${d.position[1]}`}
                        fill="none" stroke="#EF4444" strokeWidth="1.5" strokeDasharray="4,3"
                      />
                    </>
                  ) : (
                    <>
                      <line
                        x1={d.position[0]} y1={d.position[1] - w/2}
                        x2={d.position[0]} y2={d.position[1] + w/2}
                        stroke="#EF4444" strokeWidth="3" strokeLinecap="round"
                      />
                      <path
                        d={`M ${d.position[0]} ${d.position[1] - w/2} A ${w/2} ${w/2} 0 0 1 ${d.position[0]} ${d.position[1] + w/2}`}
                        fill="none" stroke="#EF4444" strokeWidth="1.5" strokeDasharray="4,3"
                      />
                    </>
                  )}
                  <text x={d.position[0]} y={d.position[1] - w/2 - 5}
                    textAnchor="middle" fontSize="8" fill="#EF4444"
                    style={{ pointerEvents: "none" }}>
                    door
                  </text>
                </g>
              );
            })}

            {/* Windows */}
            {windows.map((w: any) => {
              const isH = w.is_horizontal !== false;
              const width = w.width || 40;
              return (
                <g key={`win_${w.id}`}>
                  {isH ? (
                    <>
                      {/* Horizontal window: 3 parallel lines */}
                      <line
                        x1={w.position[0] - width/2} y1={w.position[1] - 3}
                        x2={w.position[0] + width/2} y2={w.position[1] - 3}
                        stroke="#3B82F6" strokeWidth="2"
                      />
                      <line
                        x1={w.position[0] - width/2} y1={w.position[1]}
                        x2={w.position[0] + width/2} y2={w.position[1]}
                        stroke="#93C5FD" strokeWidth="2"
                      />
                      <line
                        x1={w.position[0] - width/2} y1={w.position[1] + 3}
                        x2={w.position[0] + width/2} y2={w.position[1] + 3}
                        stroke="#3B82F6" strokeWidth="2"
                      />
                    </>
                  ) : (
                    <>
                      {/* Vertical window: 3 parallel lines */}
                      <line
                        x1={w.position[0] - 3} y1={w.position[1] - width/2}
                        x2={w.position[0] - 3} y2={w.position[1] + width/2}
                        stroke="#3B82F6" strokeWidth="2"
                      />
                      <line
                        x1={w.position[0]} y1={w.position[1] - width/2}
                        x2={w.position[0]} y2={w.position[1] + width/2}
                        stroke="#93C5FD" strokeWidth="2"
                      />
                      <line
                        x1={w.position[0] + 3} y1={w.position[1] - width/2}
                        x2={w.position[0] + 3} y2={w.position[1] + width/2}
                        stroke="#3B82F6" strokeWidth="2"
                      />
                    </>
                  )}
                  <text x={w.position[0]} y={w.position[1] - (isH ? 8 : width/2 + 10)}
                    textAnchor="middle" fontSize="8" fill="#3B82F6"
                    style={{ pointerEvents: "none" }}>
                    window
                  </text>
                </g>
              );
            })}

            {/* Draw preview: Room */}
            {mode === "draw_room" && drawStart && drawCurrent && (
              <rect
                x={Math.min(drawStart.x, drawCurrent.x)}
                y={Math.min(drawStart.y, drawCurrent.y)}
                width={Math.abs(drawCurrent.x - drawStart.x)}
                height={Math.abs(drawCurrent.y - drawStart.y)}
                fill={ROOM_COLORS[newRoomType] || "#DDD"}
                fillOpacity="0.4"
                stroke="#2563EB"
                strokeWidth="2"
                strokeDasharray="6,3"
              />
            )}

            {/* Draw preview: Wall */}
            {mode === "draw_wall" && drawStart && drawCurrent && (
              <>
                <line
                  x1={drawStart.x} y1={drawStart.y}
                  x2={drawCurrent.x} y2={drawCurrent.y}
                  stroke="#2563EB"
                  strokeWidth="5"
                  strokeLinecap="round"
                  strokeDasharray="8,4"
                />
                <circle cx={drawStart.x} cy={drawStart.y} r="5"
                  fill="#2563EB" stroke="white" strokeWidth="2" />
                <circle cx={drawCurrent.x} cy={drawCurrent.y} r="5"
                  fill="#2563EB" stroke="white" strokeWidth="2" />
              </>
            )}

            {/* Подсветка пункта из «Правок ИИ»: красное — что ИИ убрал, зелёное — что предлагает */}
            {aiGhost && (() => {
              const color = aiGhost.tone === "removed" ? "#DC2626" : "#059669";
              return aiGhost.kind === "line" ? (
                <line
                  x1={aiGhost.start[0]} y1={aiGhost.start[1]}
                  x2={aiGhost.end[0]} y2={aiGhost.end[1]}
                  stroke={color} strokeWidth="8" strokeOpacity="0.7"
                  strokeDasharray="10,6" strokeLinecap="round"
                  style={{ pointerEvents: "none" }}
                />
              ) : (
                <circle
                  cx={aiGhost.position[0]} cy={aiGhost.position[1]}
                  r={Math.max(aiGhost.width / 2, 10)}
                  fill={color} fillOpacity="0.15"
                  stroke={color} strokeWidth="3" strokeDasharray="6,4"
                  style={{ pointerEvents: "none" }}
                />
              );
            })()}
          </svg>

          {/* Legend */}
          <div className="flex gap-4 mt-2 text-xs text-gray-500">
            <span className="flex items-center gap-1">
              <span className="w-4 h-1 bg-gray-700 inline-block rounded"></span> Walls
            </span>
            <span className="flex items-center gap-1">
              <span className="w-3 h-3 rounded-full bg-red-500 inline-block"></span> Doors
            </span>
            <span className="flex items-center gap-1">
              <span className="w-3 h-2 rounded bg-blue-500 inline-block"></span> Windows
            </span>
            <span className="ml-auto text-gray-400">
              Esc = cancel · Delete = remove selected
            </span>
          </div>
        </div>

        {/* Side Panel */}
        <div className="border rounded-lg p-4 bg-white overflow-y-auto" style={{ maxHeight: "700px" }}>
          {aiReview && (
            <AiReviewPanel
              review={aiReview}
              onReviewChange={setAiReview}
              walls={walls}
              doors={doors}
              windows={windows}
              setWalls={setWalls}
              setDoors={setDoors}
              setWindows={setWindows}
              onHover={setAiGhost}
            />
          )}

          {/* Площадь квартиры — задаёт точный масштаб */}
          <div className="mb-4 p-3 bg-amber-50 border border-amber-200 rounded-lg">
            <label className="block text-sm font-semibold text-amber-900 mb-1">
              Площадь квартиры, м²
            </label>
            <input
              type="number"
              step="0.1"
              min="0"
              value={areaM2}
              onChange={(e) => setAreaM2(e.target.value)}
              placeholder="напр. 37.8"
              className="w-full border border-amber-300 rounded px-2 py-1.5 text-sm focus:border-amber-500 focus:outline-none"
            />
            <p className="text-xs text-amber-700 mt-1.5">
              Возьми с чертежа. Задаёт точный масштаб — стены, комнаты и мебель
              станут правильного размера. Применяется при сохранении.
            </p>
          </div>

          {/* Walls section */}
          <h2 className="font-semibold mb-2 flex items-center justify-between">
            <span>Walls ({walls.length})</span>
            <button
              onClick={() => switchMode("draw_wall")}
              className="text-xs px-2 py-1 bg-blue-100 text-blue-700 rounded hover:bg-blue-200"
            >
              + Add
            </button>
          </h2>

          {walls.length > 0 && (
            <div className="space-y-1 mb-4 max-h-40 overflow-y-auto">
              {walls.map((w) => {
                const len = Math.round(
                  Math.sqrt(Math.pow(w.end[0] - w.start[0], 2) + Math.pow(w.end[1] - w.start[1], 2))
                );
                const isH = Math.abs(w.end[1] - w.start[1]) < Math.abs(w.end[0] - w.start[0]);
                return (
                  <div
                    key={`wlist_${w.id}`}
                    className={`flex items-center justify-between text-xs p-1.5 rounded cursor-pointer ${
                      selectedWall === w.id ? "bg-blue-50 border border-blue-300" : "hover:bg-gray-50"
                    }`}
                    onClick={() => { setSelectedWall(w.id); setSelectedRoom(null); }}
                  >
                    <span className="text-gray-600">
                      {w.id} · {isH ? "H" : "V"} · {len}px
                    </span>
                    <button
                      onClick={(e) => { e.stopPropagation(); deleteWall(w.id); }}
                      className="text-red-400 hover:text-red-600 px-1"
                    >
                      ✕
                    </button>
                  </div>
                );
              })}
            </div>
          )}

          {/* Rooms section */}
          <h2 className="font-semibold mb-2 flex items-center justify-between border-t pt-3">
            <span>Rooms ({rooms.length})</span>
            <button
              onClick={() => switchMode("draw_room")}
              className="text-xs px-2 py-1 bg-emerald-100 text-emerald-700 rounded hover:bg-emerald-200"
            >
              + Add
            </button>
          </h2>

          {rooms.length === 0 ? (
            <div className="text-center py-6 text-gray-400">
              <p className="text-sm">No rooms yet</p>
              <p className="text-xs mt-1">Click &quot;Draw Room&quot; to add</p>
            </div>
          ) : (
            <div className="space-y-2">
              {rooms.map((room) => (
                <div
                  key={`rlist_${room.id}`}
                  className={`border rounded-lg p-2.5 ${
                    selectedRoom === room.id ? "border-blue-500 bg-blue-50" : "hover:bg-gray-50"
                  }`}
                  onClick={() => { setSelectedRoom(room.id); setSelectedWall(null); }}
                >
                  <input
                    type="text"
                    value={room.label}
                    onChange={(e) => updateRoomLabel(room.id, e.target.value)}
                    className="w-full font-medium text-sm border-b border-transparent hover:border-gray-300 focus:border-blue-500 focus:outline-none px-1 py-0.5 bg-transparent"
                  />
                  <div className="flex items-center gap-2 mt-1.5">
                    <select
                      value={room.type}
                      onChange={(e) => updateRoomType(room.id, e.target.value)}
                      className="border rounded px-2 py-1 text-xs flex-1"
                    >
                      {ROOM_TYPES.map((t) => (
                        <option key={t.value} value={t.value}>{t.label}</option>
                      ))}
                    </select>
                    <span
                      className="w-4 h-4 rounded border"
                      style={{ backgroundColor: ROOM_COLORS[room.type] || "#ccc" }}
                    />
                    <button
                      onClick={(e) => { e.stopPropagation(); deleteRoom(room.id); }}
                      className="text-red-400 hover:text-red-600 text-xs px-1"
                    >
                      ✕
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}

          {/* Summary */}
          <div className="mt-4 pt-3 border-t">
            <div className="grid grid-cols-2 gap-2 text-center">
              {(
                [
                  ["Walls", walls.length],
                  ["Rooms", rooms.length],
                  ["Doors", doors.length],
                  ["Windows", windows.length],
                ] as [string, number][]
              ).map(([label, count]) => (
                <div key={label} className="bg-gray-50 p-2 rounded">
                  <p className="text-lg font-bold">{count}</p>
                  <p className="text-xs text-gray-500">{label}</p>
                </div>
              ))}
            </div>
          </div>

          {/* Detection method */}
          {parsedPlan?.data?.method && (
            <div className="mt-3 p-2 bg-gray-50 rounded text-xs text-gray-500 text-center">
              Detection: <strong>{parsedPlan.data.method}</strong>
            </div>
          )}

          {/* Original image */}
          {latestUpload && latestUpload.file_type !== "pdf" && (
            <div className="mt-4 pt-3 border-t">
              <h3 className="text-sm font-medium text-gray-600 mb-2">Original</h3>
              <img
                src={getUploadFileUrl(projectId, latestUpload.id)}
                alt="Original"
                className="w-full rounded border"
              />
            </div>
          )}
        </div>
      </div>
    </div>
  );
}