import axios from "axios";

const API_URL = "http://localhost:8000/api/v1";
const api = axios.create({ baseURL: API_URL });

export async function getProjects() { return (await api.get('/projects/')).data; }
export async function getProject(id: string) { return (await api.get(`/projects/${id}`)).data; }
export async function createProject(name: string, styleId = "minimalism") {
  return (await api.post('/projects/', { name, style_id: styleId })).data;
}
export async function deleteProject(id: string) { await api.delete(`/projects/${id}`); }

export async function uploadPlan(projectId: string, file: File) {
  const fd = new FormData(); fd.append("file", file);
  return (await api.post(`/projects/${projectId}/upload-plan`, fd, {
    headers: { "Content-Type": "multipart/form-data" },
  })).data;
}
export async function getUploads(projectId: string) {
  return (await api.get(`/projects/${projectId}/uploads`)).data;
}
export function getUploadFileUrl(projectId: string, uploadId: string) {
  return `${API_URL}/projects/${projectId}/uploads/${uploadId}/file`;
}

// Распознавание идёт в фоне: POST сразу возвращает задачу, дальше опрашиваем.
export type ParseJob = {
  id: string;
  type: string;
  status: "queued" | "running" | "completed" | "failed";
  progress: number;
  stage: string;
  error_message?: string | null;
};

export async function startParsing(projectId: string): Promise<ParseJob> {
  return (await api.post(`/projects/${projectId}/parse`)).data;
}
export async function getJob(projectId: string, jobId: string): Promise<ParseJob> {
  return (await api.get(`/projects/${projectId}/jobs/${jobId}`)).data;
}
export async function getProjectJobs(projectId: string): Promise<ParseJob[]> {
  return (await api.get(`/projects/${projectId}/jobs`)).data;
}

const JOB_POLL_MS = 1200;
const JOB_TIMEOUT_MS = 5 * 60 * 1000;

// Ждёт завершения задачи, сообщая промежуточный статус. Не бросает на `failed` —
// возвращает задачу, причину берём из error_message.
export async function waitForJob(
  projectId: string,
  jobId: string,
  onProgress?: (job: ParseJob) => void,
): Promise<ParseJob> {
  const deadline = Date.now() + JOB_TIMEOUT_MS;
  for (;;) {
    const job = await getJob(projectId, jobId);
    onProgress?.(job);
    if (job.status === "completed" || job.status === "failed") return job;
    if (Date.now() > deadline) {
      return { ...job, status: "failed", error_message: "Распознавание идёт слишком долго. Обновите страницу позже." };
    }
    await new Promise((r) => setTimeout(r, JOB_POLL_MS));
  }
}

// Текст ошибки из ответа API (FastAPI кладёт причину в detail).
export function apiErrorText(err: unknown, fallback: string): string {
  const e = err as { response?: { data?: { detail?: unknown } }; message?: string };
  const detail = e?.response?.data?.detail;
  if (typeof detail === "string" && detail) return detail;
  if (!e?.response) return "Сервер недоступен — проверьте, что backend запущен.";
  return fallback;
}
export async function getParsedPlan(projectId: string) {
  return (await api.get(`/projects/${projectId}/parsed-plan`)).data;
}
export async function confirmParsedPlan(projectId: string) {
  return (await api.put(`/projects/${projectId}/parsed-plan`, { is_confirmed: true })).data;
}
export async function saveParsedPlan(
  projectId: string,
  data: any,
  confirm: boolean = false,
  areaM2?: number | null,
) {
  const body: any = { data, is_confirmed: confirm };
  if (areaM2 && areaM2 > 0) body.area_m2 = areaM2;
  return (await api.put(`/projects/${projectId}/parsed-plan`, body)).data;
}

// Предпросмотр правок без сохранения: сервер считает комнаты, тела стен и вырезы
// проёмов из стен редактора — то же самое, что уйдёт в 3D.
export async function previewParsedPlan(
  projectId: string,
  data: any,
  areaM2?: number | null,
  signal?: AbortSignal,
) {
  const body: any = { data };
  if (areaM2 && areaM2 > 0) body.area_m2 = areaM2;
  return (await api.post(`/projects/${projectId}/parsed-plan/preview`, body, { signal })).data;
}

export async function generateLayout(projectId: string) {
  return (await api.post(`/projects/${projectId}/generate-layout`)).data;
}
export async function getLayouts(projectId: string) {
  return (await api.get(`/projects/${projectId}/layouts`)).data;
}

export async function getSceneData(projectId: string) {
  // _t = метка времени против кеша браузера: всегда берём свежую сцену
  return (await api.get(`/projects/${projectId}/scene`, { params: { _t: Date.now() } })).data;
}

export default api;
