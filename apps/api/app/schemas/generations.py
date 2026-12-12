"""Post generation request and job status schemas."""

from __future__ import annotations

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.brand_kits import LogoKind, Platform
from app.schemas.common import ErrorBody, UtcDateTime
from app.schemas.credentials import Provider


class LogoOverlay(BaseModel):
    """Logo overlay configuration for generated images."""

    logo: LogoKind
    position: Literal["top_left", "top_right", "bottom_left", "bottom_right"]


class GenerationCreate(BaseModel):
    """Request payload to start an asynchronous post generation."""

    brand_kit_id: UUID
    platform: Platform
    provider: Provider
    text_model: str
    image_model: str | None = None
    brief: str = Field(min_length=10, max_length=2000)
    goal: Literal["awareness", "promotion", "engagement", "announcement"]
    call_to_action: str | None = Field(default=None, max_length=120)
    include_hashtags: bool
    output: Literal["caption", "caption_and_image"]
    logo_overlay: LogoOverlay | None = None


class GenerationOut(BaseModel):
    """Status and result summary of a post generation job."""

    id: UUID
    status: Literal["queued", "running", "succeeded", "partially_succeeded", "failed", "canceled"]
    stage: Literal["caption", "image", "saving"] | None
    platform: Platform
    provider: Provider
    text_model: str
    image_model: str | None
    error: ErrorBody | None
    content_id: UUID | None
    created_at: UtcDateTime
    started_at: UtcDateTime | None
    finished_at: UtcDateTime | None
