"""AI model catalog schemas."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel

from app.schemas.credentials import Provider


class ModelKind(StrEnum):
    """Supported model capability categories."""

    TEXT = "text"
    IMAGE = "image"


class ModelOut(BaseModel):
    """Single enabled model entry in the catalog."""

    id: str
    provider: Provider
    kind: ModelKind
    display_name: str
    aspect_ratios: list[str]


class ModelsOut(BaseModel):
    """Enabled models grouped by provider and kind."""

    providers: dict[Provider, dict[ModelKind, list[ModelOut]]]
