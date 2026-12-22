"""Request and response models for onboarding interactions."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel

OnboardingStep = Literal["restaurant", "personnel", "goals"]


class InteractionCreate(BaseModel):
    step: OnboardingStep
    responses: Any


class OnboardingInteractionOut(BaseModel):
    id: int
    user_id: int
    restaurant_id: int
    step: str
    responses: Any
    created_at: datetime
    updated_at: datetime


class OnboardingState(BaseModel):
    restaurant_id: int
    required_steps: list[str]
    completed_steps: list[str]
    onboarding_completed: bool
    next_step: str | None
    interactions: list[OnboardingInteractionOut]
