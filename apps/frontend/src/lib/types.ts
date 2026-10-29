export interface Project {
  id: string;
  name: string;
  style_id: string;
  status: string;
  created_at: string;
  updated_at: string;
}

export interface ProjectListResponse {
  items: Project[];
  total: number;
}

export interface UploadedPlan {
  id: string;
  project_id: string;
  original_filename: string;
  file_path: string;
  file_type: string;
  file_size: number;
  uploaded_at: string;
}

export interface Room {
  id: string;
  type: string;
  label: string;
  polygon: number[][];
  area_sqm: number;
}

export interface Wall {
  id: string;
  start: number[];
  end: number[];
  thickness: number;
}

export interface Door {
  id: string;
  position: number[];
  width: number;
  is_horizontal?: boolean;
}

export interface Window {
  id: string;
  position: number[];
  width: number;
  is_horizontal?: boolean;
}

export interface ParsedPlanData {
  rooms: Room[];
  walls: Wall[];
  doors: Door[];
  windows: Window[];
  labels: any[];
  scale: any;
}

export interface ParsedPlan {
  id: string;
  project_id: string;
  version: number;
  is_confirmed: boolean;
  data: ParsedPlanData | null;
  created_at: string;
  updated_at: string;
}

export interface ProcessingJob {
  id: string;
  project_id: string;
  type: string;
  status: string;
  progress: number;
  stage: string;
  error_message: string | null;
  created_at: string;
}

// Status badge colors
export const STATUS_COLORS: Record<string, string> = {
  draft: "bg-gray-200 text-gray-800",
  uploaded: "bg-blue-200 text-blue-800",
  parsing: "bg-yellow-200 text-yellow-800",
  parsed: "bg-orange-200 text-orange-800",
  confirmed: "bg-green-200 text-green-800",
  failed: "bg-red-200 text-red-800",
};
