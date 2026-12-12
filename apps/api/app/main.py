"""FastAPI application factory."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.utils import get_openapi
from starlette.datastructures import Headers
from starlette.responses import Response

from app.config import Settings, get_settings
from app.errors import REQUEST_MALFORMED, build_error_response, install_error_handlers
from app.middleware.request_id import RequestIdMiddleware, UnhandledErrorMiddleware
from app.routers.brand_kits import router as brand_kits_router
from app.routers.content import router as content_router
from app.routers.credentials import router as credentials_router
from app.routers.generations import router as generations_router
from app.routers.health import router as health_router
from app.routers.me import router as me_router
from app.routers.models import router as models_router
from app.schemas.common import ErrorEnvelope


class EnvelopeCORSMiddleware(CORSMiddleware):
    """CORSMiddleware whose rejected preflights use the shared ErrorEnvelope."""

    def preflight_response(self, request_headers: Headers) -> Response:
        response = super().preflight_response(request_headers)
        if response.status_code < 400:
            return response
        cors_headers = {
            k: v
            for k, v in response.headers.items()
            if k.lower() not in {"content-length", "content-type"}
        }
        return build_error_response(
            status=response.status_code,
            code=REQUEST_MALFORMED,
            message="CORS preflight request was rejected.",
            headers=cors_headers,
        )


def _install_custom_openapi(app: FastAPI) -> None:
    """Replace FastAPI default 422 validation schemas with ErrorEnvelope."""

    def custom_openapi() -> dict[str, Any]:
        if app.openapi_schema is not None:
            return app.openapi_schema

        schema = get_openapi(
            title=app.title,
            version=app.version,
            routes=app.routes,
        )
        components = schema.setdefault("components", {})
        schemas = components.setdefault("schemas", {})

        if "ErrorEnvelope" not in schemas:
            envelope_schema = ErrorEnvelope.model_json_schema(
                ref_template="#/components/schemas/{model}"
            )
            defs = envelope_schema.pop("$defs", {})
            for name, definition in defs.items():
                schemas.setdefault(name, definition)
            schemas["ErrorEnvelope"] = envelope_schema

        internal_error_response = {
            "description": "Internal server error",
            "content": {
                "application/json": {"schema": {"$ref": "#/components/schemas/ErrorEnvelope"}}
            },
        }
        for path_item in schema.get("paths", {}).values():
            if not isinstance(path_item, dict):
                continue
            for operation in path_item.values():
                if not isinstance(operation, dict):
                    continue
                responses = operation.setdefault("responses", {})
                responses.setdefault("500", internal_error_response)
                if "422" in responses:
                    responses["422"] = {
                        "description": "Validation failed",
                        "content": {
                            "application/json": {
                                "schema": {"$ref": "#/components/schemas/ErrorEnvelope"}
                            }
                        },
                    }

        schemas.pop("HTTPValidationError", None)
        schemas.pop("ValidationError", None)
        app.openapi_schema = schema
        return schema

    app.openapi = custom_openapi  # type: ignore[method-assign]


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure the FastAPI application."""
    resolved = settings if settings is not None else get_settings()
    is_prod = resolved.environment == "production"

    app = FastAPI(
        title="Marketly El Posts API",
        version="0.1.0",
        docs_url=None if is_prod else "/api/v1/docs",
        redoc_url=None,
        openapi_url=None if is_prod else "/api/v1/openapi.json",
        swagger_ui_oauth2_redirect_url=None,
    )
    app.state.settings = resolved
    install_error_handlers(app)

    # Starlette runs the last-added middleware outermost. Resulting order, outermost first:
    # RequestIdMiddleware -> CORSMiddleware -> UnhandledErrorMiddleware -> routes.
    app.add_middleware(UnhandledErrorMiddleware)
    app.add_middleware(
        EnvelopeCORSMiddleware,
        allow_origins=resolved.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=[
            "Authorization",
            "Content-Type",
            "Idempotency-Key",
            "X-Request-ID",
        ],
        expose_headers=["X-Request-ID", "Retry-After"],
        max_age=600,
    )
    # Added after CORSMiddleware so RequestIdMiddleware runs outermost (including preflight).
    app.add_middleware(RequestIdMiddleware)

    app.include_router(health_router)
    app.include_router(me_router)
    app.include_router(credentials_router)
    app.include_router(models_router)
    app.include_router(brand_kits_router)
    app.include_router(generations_router)
    app.include_router(content_router)

    _install_custom_openapi(app)
    return app
