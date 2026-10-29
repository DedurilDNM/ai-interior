import uuid
import shutil
from pathlib import Path
from typing import Optional
from fastapi import UploadFile
from app.core.config import settings


class StorageService:
    def __init__(self):
        self.base_path = Path(settings.STORAGE_PATH)
        self.base_path.mkdir(parents=True, exist_ok=True)

    def _project_dir(self, project_id: str) -> Path:
        path = self.base_path / "projects" / project_id / "original"
        path.mkdir(parents=True, exist_ok=True)
        return path

    async def save_upload(self, project_id: str, file: UploadFile) -> dict:
        ext = Path(file.filename).suffix.lower()
        stored_name = f"{uuid.uuid4().hex}{ext}"
        dest_dir = self._project_dir(project_id)
        dest_path = dest_dir / stored_name

        with open(dest_path, "wb") as buffer:
            content = await file.read()
            buffer.write(content)
            file_size = len(content)

        file_type = ext.lstrip(".")

        return {
            "original_filename": file.filename,
            "stored_filename": stored_name,
            "file_path": str(dest_path),
            "file_size": file_size,
            "file_type": file_type,
        }

    def delete_file(self, file_path: str) -> bool:
        path = Path(file_path)
        if path.exists():
            path.unlink()
            return True
        return False

    def delete_project_files(self, project_id: str) -> bool:
        dir_path = self.base_path / "projects" / project_id
        if dir_path.exists():
            shutil.rmtree(dir_path)
            return True
        return False


storage_service = StorageService()
