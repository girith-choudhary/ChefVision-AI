"""Request and response models for first-party authentication."""

from pydantic import BaseModel, Field


class Credentials(BaseModel):
    email: str = Field(min_length=3, max_length=254, pattern=r"^[A-Za-z0-9._@+-]+$")
    password: str = Field(min_length=8, max_length=128)


class SignupRequest(Credentials):
    pass


class LoginRequest(Credentials):
    pass


class RestaurantOption(BaseModel):
    id: int
    name: str


class AuthUser(BaseModel):
    id: int
    email: str
    display_name: str
    restaurant_id: int | None
    restaurant_name: str | None
    role: str | None
    onboarding_completed: bool
    onboarding_next_step: str | None


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: AuthUser
