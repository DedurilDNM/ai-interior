from datetime import datetime
from typing import Optional, List, Any
from pydantic import BaseModel


class FurnitureItem(BaseModel):
    id: str
    name: str
    category: str  # bed, sofa, table, chair, etc
    room_id: str
    x: float  # position
    y: float
    width: float
    height: float
    rotation: float = 0  # degrees
    color: str = '#8B5CF6'


class LayoutVariantResponse(BaseModel):
    id: str
    project_id: str
    variant_number: int
    is_selected: bool
    furniture: Optional[List[Any]] = None
    style_id: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class LayoutListResponse(BaseModel):
    items: List[LayoutVariantResponse]
    total: int
