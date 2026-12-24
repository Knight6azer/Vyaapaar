"""
schemas.py — Pydantic Data Transfer Objects for BGAI
=====================================================
Request / response validation shapes using Pydantic v2.
"""

from datetime import datetime
from typing import Any, Dict, Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


# ---------------------------------------------------------------------------
# Token
# ---------------------------------------------------------------------------

class Token(BaseModel):
    access_token: str
    token_type: str
    user_id: int
    name: str


class TokenData(BaseModel):
    email: Optional[str] = None


# ---------------------------------------------------------------------------
# User
# ---------------------------------------------------------------------------

class UserBase(BaseModel):
    email: EmailStr
    name: str = Field(min_length=1, max_length=120)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: EmailStr) -> str:
        return str(v).strip().lower()

    @field_validator("name")
    @classmethod
    def strip_name(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Name cannot be blank")
        return cleaned


class UserCreate(UserBase):
    password: str = Field(min_length=8, max_length=256)
    company: Optional[str] = Field(default="", max_length=160)


class UserUpdate(BaseModel):
    """Partial update schema — clients cannot modify role or email_verified."""
    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    company: Optional[str] = Field(default=None, max_length=160)

    @field_validator("name")
    @classmethod
    def strip_optional_name(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Name cannot be blank")
        return cleaned


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class User(UserBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    company: Optional[str] = None
    role: str
    email_verified: bool
    last_login: Optional[datetime] = None
    created_at: datetime


# ---------------------------------------------------------------------------
# Business Data
# ---------------------------------------------------------------------------

class BusinessDataBase(BaseModel):
    data_type: str = Field(min_length=1, max_length=80)
    data: Dict[str, Any]
    description: Optional[str] = Field(default="", max_length=500)

    @field_validator("data_type")
    @classmethod
    def strip_data_type(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("data_type cannot be blank")
        return cleaned


class BusinessDataCreate(BusinessDataBase):
    pass


class BusinessData(BusinessDataBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    timestamp: datetime
    created_at: datetime


# ---------------------------------------------------------------------------
# Predictions
# ---------------------------------------------------------------------------

class MetricsSchema(BaseModel):
    r2_score: Optional[float] = None
    mae: Optional[float] = None
    rmse: Optional[float] = None
    cv_r2_mean: Optional[float] = None
    baseline_mae: Optional[float] = None
    baseline_rmse: Optional[float] = None
    baseline_r2: Optional[float] = None


class PredictionBase(BaseModel):
    name: Optional[str] = Field(default="Unnamed Prediction", max_length=160)
    model_type: str = Field(min_length=1, max_length=80)
    input_data: Dict[str, Any]


class PredictionCreate(PredictionBase):
    target_column: Optional[str] = Field(default=None, max_length=120)


class Prediction(PredictionBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    output_data: Optional[Dict[str, Any]] = None
    confidence: Optional[float] = None
    accuracy_score: Optional[float] = None
    status: str
    created_at: datetime


# ---------------------------------------------------------------------------
# Feedback
# ---------------------------------------------------------------------------

class FeedbackCreate(BaseModel):
    type: Literal["rating", "suggestion", "bug"]
    rating: Optional[int] = None
    message: Optional[str] = Field(default=None, max_length=2000)

    @field_validator("rating")
    @classmethod
    def rating_range(cls, v: Optional[int]) -> Optional[int]:
        if v is not None and not (1 <= v <= 5):
            raise ValueError("Rating must be between 1 and 5")
        return v


class Feedback(FeedbackCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    status: str
    created_at: datetime


# ---------------------------------------------------------------------------
# Integration (local metadata records)
# ---------------------------------------------------------------------------

class IntegrationCreate(BaseModel):
    service: str = Field(min_length=1, max_length=80)
    config: Dict[str, Any] = Field(default_factory=dict)

    @field_validator("service")
    @classmethod
    def strip_service(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("service cannot be blank")
        return cleaned


class Integration(IntegrationCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    is_active: bool
    created_at: datetime
    updated_at: datetime


# ---------------------------------------------------------------------------
# Dashboard Summary (aggregated KPI response)
# ---------------------------------------------------------------------------

class DashboardSummary(BaseModel):
    total_predictions: int
    total_data_records: int
    active_integrations: int
    avg_r2_score: Optional[float] = None
    avg_confidence: Optional[float] = None
    completed_predictions: int
    failed_predictions: int
