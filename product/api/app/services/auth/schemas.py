"""Request and response models for first-party authentication."""

from pydantic import BaseModel, Field


class Credentials(BaseModel):
    email: str = Field(min_length=3, max_length=254, pattern=r"^[A-Za-z0-9._@+-]+$")
    password: str = Field(min_length=8, max_length=128)


class SignupRequest(Credentials):
    pass


class LoginRequest(Credentials):
    password: str = Field(min_length=1, max_length=128)


class ForgotPasswordRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254, pattern=r"^[A-Za-z0-9._@+-]+$")


class ResetPasswordRequest(BaseModel):
    code: str = Field(min_length=10, max_length=10, pattern=r"^[A-Za-z0-9]{10}$")
    password: str = Field(min_length=8, max_length=128)
    confirm_password: str = Field(min_length=8, max_length=128)


class VerifyPasswordResetRequest(BaseModel):
    code: str = Field(min_length=10, max_length=10, pattern=r"^[A-Za-z0-9]{10}$")


class PasswordResetRequested(BaseModel):
    status: str = "sent"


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
    is_admin: bool = False


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: AuthUser
