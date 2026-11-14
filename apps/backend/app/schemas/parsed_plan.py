from datetime import datetime
from typing import Optional, Any, List
from pydantic import BaseModel


class ParsedPlanData(BaseModel):
    rooms: List[Any] = []
    walls: List[Any] = []
    render_walls: List[Any] = []
    doors: List[Any] = []
    windows: List[Any] = []
    labels: List[Any] = []
    scale: Optional[Any] = None
    # след ИИ-судьи (app/parsing/ai_reviewer.py): предложено/применено/отклонено
    ai_review: Optional[Any] = None
    # откуда геометрия («image» — стены с реальной толщиной) и как подложить
    # исходную картинку под план: geometry.norm {scale, dx, dy}, geometry.image_size
    geometry: Optional[Any] = None
    method: Optional[str] = None


class ParsedPlanResponse(BaseModel):
    id: str
    project_id: str
    version: int
    is_confirmed: bool
    data: Optional[ParsedPlanData] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ParsedPlanUpdate(BaseModel):
    data: Optional[ParsedPlanData] = None
    is_confirmed: Optional[bool] = None
    # площадь квартиры в м² (вводит пользователь) — для точного масштаба (ppm)
    area_m2: Optional[float] = None
