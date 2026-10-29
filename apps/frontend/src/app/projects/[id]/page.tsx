"use client";

import { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import {
  getProject, uploadPlan, startParsing, getParsedPlan,
  getUploads, getUploadFileUrl, generateLayout, getLayouts,
  waitForJob, getProjectJobs, apiErrorText,
} from "@/lib/api";
import { Project, ParsedPlan, UploadedPlan, STATUS_COLORS } from "@/lib/types";

export default function ProjectDetailPage() {
  const params = useParams();
  const router = useRouter();
  const projectId = params.id as string;

  const [project, setProject] = useState<Project | null>(null);
  const [parsedPlan, setParsedPlan] = useState<ParsedPlan | null>(null);
  const [uploads, setUploads] = useState<UploadedPlan[]>([]);
  const [hasLayout, setHasLayout] = useState(false);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [parsing, setParsing] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [message, setMessage] = useState("");

  const fetchAll = async () => {
    try {
      const [proj, uploadsData] = await Promise.all([
        getProject(projectId), getUploads(projectId),
      ]);
      setProject(proj);
      setUploads(uploadsData.items);
      try { setParsedPlan(await getParsedPlan(projectId)); } catch {}
      try { const l = await getLayouts(projectId); setHasLayout(l.items.length > 0); } catch {}
    } catch (err) { console.error("Failed", err); }
    finally { setLoading(false); }
  };

  // Распознавание — фоновая задача на сервере: следим за ней до конца.
  const followJob = async (jobId: string) => {
    setParsing(true);
    try {
      const job = await waitForJob(projectId, jobId, (j) =>
        setMessage(`Распознаю план… ${j.progress || 0}%`));
      if (job.status === "completed") {
        setMessage("План распознан.");
        await fetchAll();
      } else {
        setMessage(job.error_message || "Не удалось распознать план.");
      }
    } finally {
      setParsing(false);
    }
  };

  useEffect(() => {
    fetchAll();
    // если распознавание уже идёт (например, страницу перезагрузили) — подхватываем
    getProjectJobs(projectId)
      .then((jobs) => {
        const active = jobs.find((j) =>
          j.type === "parse_plan" && (j.status === "queued" || j.status === "running"));
        if (active) followJob(active.id).catch((err) =>
          setMessage(apiErrorText(err, "Не удалось получить статус распознавания.")));
      })
      .catch(() => {});
  }, [projectId]);

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]; if (!file) return;
    setUploading(true); setMessage("");
    try { await uploadPlan(projectId, file); setMessage("Uploaded!"); fetchAll(); }
    catch { setMessage("Upload failed!"); }
    finally { setUploading(false); }
  };

  const handleParse = async () => {
    setParsing(true); setMessage("Распознаю план…");
    try {
      const job = await startParsing(projectId);
      await followJob(job.id);
    } catch (err) {
      setMessage(apiErrorText(err, "Не удалось запустить распознавание."));
      setParsing(false);
    }
  };

  const handleLayout = async () => {
    setGenerating(true); setMessage("");
    try { await generateLayout(projectId); setMessage("Layout generated!"); fetchAll(); }
    catch { setMessage("Layout failed!"); }
    finally { setGenerating(false); }
  };

  if (loading) return <p className="text-gray-500 p-8">Loading...</p>;
  if (!project) return <p className="text-red-500 p-8">Not found</p>;

  const latest = uploads[0] || null;
  const confirmed = parsedPlan?.is_confirmed || false;

  const steps = [
    { name: "Upload", done: !!latest },
    { name: "Parse", done: !!parsedPlan },
    { name: "Confirm", done: confirmed },
    { name: "Layout", done: hasLayout },
    { name: "3D View", done: false },
  ];

  return (
    <div>
      <button onClick={() => router.push('/projects')}
        className="text-sm text-blue-600 hover:underline mb-1">&larr; Back</button>
      <h1 className="text-2xl font-bold">{project.name}</h1>
      <div className="flex items-center gap-3 mt-2 mb-6">
        <span className={`px-2 py-1 rounded text-xs font-medium ${
          STATUS_COLORS[project.status] || "bg-gray-200"}`}>{project.status}</span>
        <span className="text-sm text-gray-500">{project.style_id}</span>
      </div>

      {message && <div className="mb-4 p-3 bg-blue-50 text-blue-800 rounded-lg">{message}</div>}

      {/* Progress */}
      <div className="flex items-center gap-1 mb-8 flex-wrap">
        {steps.map((s, i) => (
          <div key={s.name} className="flex items-center gap-1">
            <div className={`w-7 h-7 rounded-full flex items-center justify-center text-xs font-bold ${
              s.done ? "bg-green-500 text-white" : "bg-gray-200 text-gray-500"}`}>{i+1}</div>
            <span className={`text-xs ${s.done ? "text-green-700" : "text-gray-400"}`}>{s.name}</span>
            {i < steps.length - 1 && <div className={`w-8 h-0.5 ${
              s.done ? "bg-green-500" : "bg-gray-200"}`}/>}
          </div>
        ))}
      </div>

      <div className="grid gap-4">
        {/* Step 1 */}
        <div className="border rounded-lg p-5 bg-white">
          <h2 className="text-lg font-semibold mb-2">Step 1: Upload Plan</h2>
          <input type="file" accept=".png,.jpg,.jpeg,.pdf" onChange={handleUpload}
            disabled={uploading}
            className="block w-full text-sm text-gray-500 file:mr-4 file:py-2 file:px-4 file:rounded-lg file:border-0 file:bg-blue-50 file:text-blue-700" />
          {latest && (
            <div className="mt-3 p-3 bg-green-50 rounded">
              <p className="text-sm text-green-800">Uploaded: {latest.original_filename}</p>
              {latest.file_type !== 'pdf' && (
                <img src={getUploadFileUrl(projectId, latest.id)} className="mt-2 max-h-32 rounded border" />
              )}
            </div>
          )}
        </div>

        {/* Step 2 */}
        <div className="border rounded-lg p-5 bg-white">
          <h2 className="text-lg font-semibold mb-2">Step 2: Parse Plan</h2>
          <button onClick={handleParse} disabled={parsing || !latest}
            className="bg-green-600 text-white px-6 py-2 rounded-lg hover:bg-green-700 disabled:opacity-50">
            {parsing ? 'Parsing...' : 'Parse Plan'}</button>
          {parsedPlan?.data && (
            <div className="mt-3 flex gap-3 text-sm text-gray-600">
              <span>{parsedPlan.data.rooms?.length || 0} rooms</span>
              <span>{parsedPlan.data.walls?.length || 0} walls</span>
            </div>
          )}
        </div>

        {/* Step 3 */}
        <div className="border rounded-lg p-5 bg-white">
          <h2 className="text-lg font-semibold mb-2">Step 3: Edit & Confirm Plan</h2>
          <p className="text-sm text-gray-500 mb-3">Draw rooms, set types, confirm</p>
          <button onClick={() => router.push(`/projects/${projectId}/confirm`)}
            disabled={!parsedPlan}
            className="bg-orange-600 text-white px-6 py-2 rounded-lg hover:bg-orange-700 disabled:opacity-50">
            {confirmed ? 'Edit Plan' : 'Edit & Confirm'}</button>
          {confirmed && <span className="ml-3 text-green-600 text-sm">Confirmed!</span>}
        </div>

        {/* Step 4 */}
        <div className={`border rounded-lg p-5 ${confirmed ? 'bg-white' : 'bg-gray-50 opacity-60'}`}>
          <h2 className="text-lg font-semibold mb-2">Step 4: Generate Layout</h2>
          <p className="text-sm text-gray-500 mb-3">Auto-place furniture</p>
          <div className="flex gap-3">
            <button onClick={handleLayout} disabled={generating || !confirmed}
              className="bg-purple-600 text-white px-6 py-2 rounded-lg hover:bg-purple-700 disabled:opacity-50">
              {generating ? 'Generating...' : 'Generate Layout'}</button>
            {hasLayout && (
              <button onClick={() => router.push(`/projects/${projectId}/layout`)}
                className="border border-purple-600 text-purple-600 px-6 py-2 rounded-lg hover:bg-purple-50">
                View 2D Layout</button>
            )}
          </div>
        </div>

        {/* Step 5: 3D VIEW */}
        <div className={`border rounded-lg p-5 ${hasLayout ? 'bg-white' : 'bg-gray-50 opacity-60'}`}>
          <h2 className="text-lg font-semibold mb-2">Step 5: View in 3D</h2>
          <p className="text-sm text-gray-500 mb-3">Explore your apartment in 3D</p>
          <button onClick={() => router.push(`/projects/${projectId}/viewer`)}
            disabled={!hasLayout}
            className="bg-indigo-600 text-white px-6 py-2 rounded-lg hover:bg-indigo-700 disabled:opacity-50">
            Open 3D Viewer</button>
        </div>
      </div>
    </div>
  );
}
