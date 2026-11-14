"use client";

import { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import dynamic from "next/dynamic";
import { getSceneData, getProject } from "@/lib/api";

// Dynamic import — Three.js only works client-side
const Scene3D = dynamic(() => import("@/components/Scene3D"), {
  ssr: false,
  loading: () => <div className="flex items-center justify-center h-full">
    <p className="text-gray-500">Loading 3D scene...</p></div>,
});

export default function ViewerPage() {
  const params = useParams();
  const router = useRouter();
  const projectId = params.id as string;

  const [sceneData, setSceneData] = useState<any>(null);
  const [project, setProject] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    const load = async () => {
      try {
        const [scene, proj] = await Promise.all([
          getSceneData(projectId),
          getProject(projectId),
        ]);
        setSceneData(scene);
        setProject(proj);
      } catch (err: any) {
        setError(err?.response?.data?.detail || "Failed to load 3D scene");
      } finally {
        setLoading(false);
      }
    };
    load();
  }, [projectId]);

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-screen">
        <p className="text-gray-500 text-lg">Loading 3D scene...</p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="p-8">
        <button onClick={() => router.push(`/projects/${projectId}`)}
          className="text-sm text-blue-600 hover:underline mb-4">&larr; Back</button>
        <div className="bg-red-50 text-red-700 p-4 rounded-lg">
          <p className="font-medium">Cannot load 3D scene</p>
          <p className="text-sm mt-1">{error}</p>
          <p className="text-sm mt-2">Make sure you have:</p>
          <ul className="text-sm mt-1 list-disc ml-5">
            <li>Uploaded a plan</li>
            <li>Parsed the plan</li>
            <li>Confirmed the plan</li>
            <li>Generated a layout</li>
          </ul>
        </div>
      </div>
    );
  }

  return (
    <div className="h-screen flex flex-col">
      {/* Header */}
      <div className="bg-white border-b px-4 py-3 flex items-center justify-between">
        <div className="flex items-center gap-4">
          <button onClick={() => router.push(`/projects/${projectId}`)}
            className="text-sm text-blue-600 hover:underline">&larr; Back</button>
          <div>
            <h1 className="text-lg font-bold">{project?.name || "3D View"}</h1>
            <p className="text-xs text-gray-500">
              {sceneData?.walls?.length || 0} walls | 
              {sceneData?.rooms?.length || 0} rooms | 
              {sceneData?.furniture?.length || 0} furniture
            </p>
          </div>
        </div>
        <div className="text-xs text-gray-400">
          Drag to rotate | Scroll to zoom | Right-drag to pan
        </div>
      </div>

      {/* 3D Canvas */}
      <div className="flex-1 bg-gray-100 relative">
        {sceneData && <Scene3D data={sceneData} />}
        <ScaleBadge method={sceneData?.scale_method} />
      </div>
    </div>
  );
}

// Плашка масштаба сбоку на 3D: показывает, как посчитан масштаб —
// точно (пол по чертежу) или приблизительно (фолбэк ×1.5).
function ScaleBadge({ method }: { method?: string }) {
  const map: Record<string, { label: string; cls: string; dot: string }> = {
    image_floor: {
      label: "Масштаб точный (по чертежу)",
      cls: "bg-green-50 text-green-800 border-green-300",
      dot: "bg-green-500",
    },
    rooms_area: {
      label: "Масштаб точный (по площади квартиры)",
      cls: "bg-green-50 text-green-800 border-green-300",
      dot: "bg-green-500",
    },
    doors: {
      label: "Масштаб по дверям (уточните площадью)",
      cls: "bg-amber-50 text-amber-800 border-amber-300",
      dot: "bg-amber-500",
    },
    "fallback_1.5": {
      label: "Масштаб приблизительный (×1.5)",
      cls: "bg-amber-50 text-amber-800 border-amber-300",
      dot: "bg-amber-500",
    },
  };
  const cfg = (method && map[method]) || {
    label: "Масштаб не калиброван",
    cls: "bg-gray-50 text-gray-600 border-gray-300",
    dot: "bg-gray-400",
  };
  return (
    <div
      className={`absolute top-3 right-3 z-10 flex items-center gap-2 rounded-lg border px-3 py-1.5 text-xs font-medium shadow-sm ${cfg.cls}`}
    >
      <span className={`inline-block h-2 w-2 rounded-full ${cfg.dot}`} />
      {cfg.label}
    </div>
  );
}
