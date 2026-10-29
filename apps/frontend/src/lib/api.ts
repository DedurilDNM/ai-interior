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

export async function startParsing(projectId: string) {
  return (await api.post(`/projects/${projectId}/parse`)).data;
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
