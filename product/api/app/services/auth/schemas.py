"""Request and response models for first-party authentication."""

from pydantic import BaseModel, Field


class Credentials(BaseModel):
    username: str = Field(min_length=3, max_length=64, pattern=r"^[A-Za-z0-9._-]+$")
    password: str = Field(min_length=8, max_length=128)


class SignupRequest(Credentials):
    restaurant_id: int | None = None


class LoginRequest(Credentials):
    pass


class RestaurantOption(BaseModel):
    id: int
    name: str


class AuthUser(BaseModel):
    id: int
    username: str
    display_name: str
    restaurant_id: int
    restaurant_name: str | None
    role: str


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: AuthUser
