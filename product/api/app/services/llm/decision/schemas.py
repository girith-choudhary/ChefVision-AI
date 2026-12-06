from typing import Any

from pydantic import BaseModel


class ImageDecision(BaseModel):
    model: str
    workflow: str
    workflow_confidence: float
    is_food_image: float
    answers: dict[str, Any]
