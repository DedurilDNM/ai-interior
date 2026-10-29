from fastapi import APIRouter
from app.api.v1.routes import health, projects, uploads, parsing, parsed_plan, layout, scene

api_router = APIRouter()

api_router.include_router(health.router, tags=["Health"])
api_router.include_router(projects.router, prefix="/projects", tags=["Projects"])
api_router.include_router(uploads.router, prefix="/projects", tags=["Uploads"])
api_router.include_router(parsing.router, prefix="/projects", tags=["Parsing"])
api_router.include_router(parsed_plan.router, prefix="/projects", tags=["Parsed Plan"])
api_router.include_router(layout.router, prefix="/projects", tags=["Layout"])
api_router.include_router(scene.router, prefix="/projects", tags=["3D Scene"])
