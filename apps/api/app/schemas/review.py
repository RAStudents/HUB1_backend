# apps/api/app/schemas/review.py

import logging
from typing import Literal

from pydantic import BaseModel, ConfigDict

logger = logging.getLogger(__name__)


class ReviewDecisionDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: Literal["accepted", "rejected"]


class SampleStatusUpdateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["unlabeled", "in_progress", "in_review", "accepted", "rejected"]


class ReviewStatusDTO(BaseModel):
    sample_id: int
    status: str
