"""Brand Kit and logo asset schemas."""

from __future__ import annotations

from enum import StrEnum
from typing import Literal
from uuid import UUID

from pydantic import BaseModel

from app.schemas.common import UtcDateTime


class Platform(StrEnum):
    """Supported social media target platforms."""

    FACEBOOK = "facebook"
    INSTAGRAM = "instagram"
    LINKEDIN = "linkedin"


class LogoKind(StrEnum):
    """Brand logo variant slots."""

    PRIMARY = "primary"
    LIGHT = "light"
    ICON = "icon"


class ColorEntry(BaseModel):
    """Brand color swatch definition."""

    hex: str
    label: str | None = None
    role: Literal["primary", "secondary", "accent", "neutral", "background"]


class FontSpec(BaseModel):
    """Typography family and fallback specification."""

    family: str
    fallback: Literal["serif", "sans-serif", "monospace"]


class Fonts(BaseModel):
    """Heading and body font configuration."""

    heading: FontSpec
    body: FontSpec


class BrandKitCreate(BaseModel):
    """Payload to create a Brand Kit."""

    name: str
    colors: list[ColorEntry]
    fonts: Fonts


class BrandKitUpdate(BaseModel):
    """Partial update payload for a Brand Kit."""

    name: str | None = None
    colors: list[ColorEntry] | None = None
    fonts: Fonts | None = None


class LogoOut(BaseModel):
    """Signed metadata for an uploaded Brand Kit logo."""

    kind: LogoKind
    url: str
    mime_type: str
    width: int
    height: int
    expires_at: UtcDateTime


class BrandKitOut(BaseModel):
    """Full Brand Kit representation."""

    id: UUID
    name: str
    colors: list[ColorEntry]
    fonts: Fonts
    logos: list[LogoOut]
    created_at: UtcDateTime
    updated_at: UtcDateTime
