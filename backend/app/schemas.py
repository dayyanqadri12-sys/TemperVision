import re
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=3, max_length=120)
    email: EmailStr
    role: str = Field(min_length=2, max_length=80)
    password: str = Field(min_length=8, max_length=128)

    @field_validator("full_name", "role")
    @classmethod
    def strip_text(cls, value: str) -> str:
        cleaned_value = value.strip()
        if len(cleaned_value) < 3:
            raise ValueError("This field cannot be empty.")
        return cleaned_value

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, value: str) -> str:
        checks = [
            re.search(r"[a-z]", value),
            re.search(r"[A-Z]", value),
            re.search(r"\d", value),
            re.search(r"[^A-Za-z0-9]", value),
        ]
        if not all(checks):
            raise ValueError("Password must include uppercase, lowercase, number, and symbol.")
        return value


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: EmailStr
    role: str
    created_at: datetime


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class AnalysisResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    original_filename: str
    content_type: str
    file_size: int
    status: str
    verdict: str | None
    manipulated_probability: float | None
    confidence: float | None
    edited_percent: float | None
    error_message: str | None
    created_at: datetime
    completed_at: datetime | None
    original_url: str
    mask_url: str | None
    heatmap_url: str | None
    overlay_url: str | None
    report_url: str | None


class TrendPoint(BaseModel):
    date: str
    authentic: int
    manipulated: int


class DashboardResponse(BaseModel):
    total_analyses: int
    manipulated_found: int
    authentic_found: int
    reports_generated: int
    average_confidence: float | None
    processing: int
    failed: int
    trends: list[TrendPoint]
    recent: list[AnalysisResponse]
