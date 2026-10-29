"use client";

import { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { getParsedPlan, getLayouts } from "@/lib/api";

export default function LayoutPage() {
  const params = useParams();
  const router = useRouter();
  const projectId = params.id as string;

  const [parsedPlan, setParsedPlan] = useState<any>(null);
  const [layout, setLayout] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const load = async () => {
      try {
        const [parsed, layouts] = await Promise.all([
          getParsedPlan(projectId), getLayouts(projectId),
        ]);
        setParsedPlan(parsed);
        if (layouts.items.length > 0) setLayout(layouts.items[0]);
      } catch (err) { console.error("Failed", err); }
      finally { setLoading(false); }
    };
    load();
  }, [projectId]);

  if (loading) return <p className="text-gray-500 p-8">Loading...</p>;
  if (!parsedPlan || !layout) return <p className="text-red-500 p-8">No layout found.</p>;

  const data = parsedPlan.data;
  const furniture = layout.furniture || [];

  const calcViewBox = () => {
    let ax: number[] = [], ay: number[] = [];
    data.rooms.forEach((r: any) => r.polygon.forEach((p: number[]) => { ax.push(p[0]); ay.push(p[1]); }));
    data.walls.forEach((w: any) => { ax.push(w.start[0], w.end[0]); ay.push(w.start[1], w.end[1]); });
    furniture.forEach((f: any) => { ax.push(f.x, f.x + f.width); ay.push(f.y, f.y + f.height); });
    if (ax.length === 0) return "0 0 1000 850";
    const pad = 30;
    return `${Math.min(...ax)-pad} ${Math.min(...ay)-pad} ${Math.max(...ax)-Math.min(...ax)+pad*2} ${Math.max(...ay)-Math.min(...ay)+pad*2}`;
  };

  const roomColors: Record<string, string> = { living_room: "#DBEAFE", kitchen: "#FEF3C7", bedroom: "#E0E7FF", bathroom: "#D1FAE5", corridor: "#F3F4F6" };

  return (
    <div>
      <button onClick={() => router.push(`/projects/${projectId}`)}
        className="text-sm text-blue-600 hover:underline mb-2">&larr; Back</button>
      <h1 className="text-2xl font-bold mb-4">Furniture Layout (2D)</h1>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 border rounded-lg p-4 bg-white">
          <svg viewBox={calcViewBox()} className="w-full border rounded bg-gray-50" style={{minHeight:"400px"}}>
            {data.walls.map((w: any) => (
              <line key={w.id} x1={w.start[0]} y1={w.start[1]} x2={w.end[0]} y2={w.end[1]} stroke="#374151" strokeWidth="3" strokeLinecap="round" />
            ))}
            {data.rooms.map((r: any) => (
              <polygon key={r.id} points={r.polygon.map((p:number[]) => `${p[0]},${p[1]}`).join(" ")} fill={roomColors[r.type]||"#F0F0F0"} fillOpacity="0.3" />
            ))}
            {furniture.map((f: any) => (
              <g key={f.id}>
                <rect x={f.x} y={f.y} width={f.width} height={f.height} fill={f.color||"#8B5CF6"} fillOpacity="0.7" stroke="#4C1D95" strokeWidth="1" rx="3" />
                <text x={f.x+f.width/2} y={f.y+f.height/2+4} textAnchor="middle" fontSize="9" fill="#fff" fontWeight="bold">{f.name}</text>
              </g>
            ))}
          </svg>
        </div>
        <div className="border rounded-lg p-4 bg-white">
          <h2 className="font-semibold mb-3">Furniture ({furniture.length})</h2>
          <div className="space-y-1 max-h-96 overflow-y-auto">
            {furniture.map((f: any) => (
              <div key={f.id} className="flex items-center gap-2 bg-gray-50 px-3 py-2 rounded text-sm">
                <span className="w-3 h-3 rounded" style={{backgroundColor: f.color}}></span>
                <span>{f.name}</span>
                <span className="text-gray-400 text-xs ml-auto">{f.room_id}</span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
