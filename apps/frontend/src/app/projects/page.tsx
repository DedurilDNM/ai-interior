"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { getProjects, deleteProject } from "@/lib/api";
import { Project, STATUS_COLORS } from "@/lib/types";

export default function ProjectsPage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [loading, setLoading] = useState(true);
  const router = useRouter();

  const fetchProjects = async () => {
    try {
      const data = await getProjects();
      setProjects(data.items);
    } catch (err) {
      console.error("Failed to fetch projects", err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchProjects();
  }, []);

  const handleDelete = async (id: string) => {
    if (!confirm("Delete this project?")) return;
    await deleteProject(id);
    fetchProjects();
  };

  if (loading) {
    return <p className="text-gray-500">Loading projects...</p>;
  }

  return (
    <div>
      <h1 className="text-2xl font-bold mb-6">Projects</h1>

      {projects.length === 0 ? (
        <div className="text-center py-12 bg-gray-50 rounded-lg">
          <p className="text-gray-500 mb-4">No projects yet</p>
          <a
            href="/projects/new"
            className="bg-blue-600 text-white px-6 py-2 rounded-lg hover:bg-blue-700"
          >
            Create your first project
          </a>
        </div>
      ) : (
        <div className="grid gap-4">
          {projects.map((project) => (
            <div
              key={project.id}
              className="border rounded-lg p-4 hover:shadow-md cursor-pointer bg-white flex justify-between items-center"
            >
              <div
                onClick={() => router.push(`/projects/${project.id}`)}
                className="flex-1"
              >
                <h2 className="text-lg font-semibold">{project.name}</h2>
                <div className="flex items-center gap-3 mt-2">
                  <span
                    className={`px-2 py-1 rounded text-xs font-medium ${
                      STATUS_COLORS[project.status] || "bg-gray-200"
                    }`}
                  >
                    {project.status}
                  </span>
                  <span className="text-sm text-gray-500">
                    {project.style_id}
                  </span>
                  <span className="text-sm text-gray-400">
                    {new Date(project.created_at).toLocaleDateString()}
                  </span>
                </div>
              </div>
              <button
                onClick={() => handleDelete(project.id)}
                className="text-red-500 hover:text-red-700 ml-4"
              >
                Delete
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
