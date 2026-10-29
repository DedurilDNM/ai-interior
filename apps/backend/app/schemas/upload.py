from datetime import datetime
from typing import List
from pydantic import BaseModel


class UploadResponse(BaseModel):
    id: str
    project_id: str
    original_filename: str
    file_path: str
    file_type: str
    file_size: int
    uploaded_at: datetime

    class Config:
        from_attributes = True


class UploadListResponse(BaseModel):
    items: List[UploadResponse]
    total: int
