# apps/api/app/schemas/annotation.py

import logging
from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field, ConfigDict

logger = logging.getLogger(__name__)


class BoxDTO(BaseModel):
    # Нормализованные координаты (0.0 .. 1.0)
    model_config = ConfigDict(extra="forbid")
    x: float = Field(..., description="Центр X")
    y: float = Field(..., description="Центр Y")
    width: float
    height: float


class ObbDTO(BaseModel):
    # В API угол передаётся в ГРАДУСАХ, в txt хранится в радианах
    model_config = ConfigDict(extra="forbid")
    x: float
    y: float
    width: float
    height: float
    angle_deg: float = Field(0.0, description="Угол поворота (yaw) в градусах")


class PointDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")
    x: float
    y: float


class PolygonDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")
    points: List[PointDTO]


class AnnotationItemDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: Optional[int] = None
    class_id: int
    # В зависимости от task датасета заполняется ровно одно поле (плейсхолдер-бокс сюда не попадает!)
    box: Optional[BoxDTO] = None
    obb: Optional[ObbDTO] = None
    polygon: Optional[PolygonDTO] = None


class FrameAnnotationsDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sample_id: int
    items: List[AnnotationItemDTO]
    saved: bool = False
    saved_at: Optional[datetime] = None
