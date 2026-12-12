"""JWT test token and JWKS factory helpers."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Literal
from uuid import uuid4

import httpx
import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec, rsa

DEFAULT_ISSUER = "http://127.0.0.1:54321/auth/v1"


@dataclass(frozen=True)
class KeyPair:
    """Asymmetric signing keypair for ES256/RS256 unit tests."""

    kid: str
    alg: Literal["ES256", "RS256"]
    private_key: ec.EllipticCurvePrivateKey | rsa.RSAPrivateKey

    @classmethod
    def generate(cls, alg: Literal["ES256", "RS256"] = "ES256", kid: str | None = None) -> KeyPair:
        resolved_kid = kid or f"key-{uuid4().hex[:8]}"
        if alg == "ES256":
            priv: ec.EllipticCurvePrivateKey | rsa.RSAPrivateKey = ec.generate_private_key(
                ec.SECP256R1()
            )
        else:
            priv = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        return cls(kid=resolved_kid, alg=alg, private_key=priv)

    def public_jwk(self) -> dict[str, Any]:
        """Serialize the public key as a JWKS entry with kid, alg, and use=sig."""
        pub = self.private_key.public_key()
        if self.alg == "ES256":
            raw = jwt.algorithms.ECAlgorithm(jwt.algorithms.ECAlgorithm.SHA256).to_jwk(
                pub, as_dict=True
            )
        else:
            raw = jwt.algorithms.RSAAlgorithm(jwt.algorithms.RSAAlgorithm.SHA256).to_jwk(
                pub, as_dict=True
            )
        raw["kid"] = self.kid
        raw["alg"] = self.alg
        raw["use"] = "sig"
        return raw

    def public_key_pem(self) -> bytes:
        """Return PEM-encoded SPKI bytes of the public key."""
        return self.private_key.public_key().public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )


def jwks_document(*keys: KeyPair) -> dict[str, list[dict[str, Any]]]:
    """Build a standard JWKS JSON document from KeyPair instances."""
    return {"keys": [key.public_jwk() for key in keys]}


def _b64url(data: dict[str, Any]) -> str:
    raw = json.dumps(data, separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def make_token(
    key: KeyPair | None = None,
    *,
    kid: str | None = None,
    alg: str | None = None,
    signing_key: Any = None,
    omit: Iterable[str] = (),
    headers: dict[str, Any] | None = None,
    **claim_overrides: Any,
) -> str:
    """Mint a JWT for unit tests with Supabase-compatible default claims."""
    now = datetime.now(UTC)
    claims: dict[str, Any] = {
        "sub": str(uuid4()),
        "email": "user@example.test",
        "aud": "authenticated",
        "iss": DEFAULT_ISSUER,
        "role": "authenticated",
        "exp": int((now + timedelta(seconds=3600)).timestamp()),
        "iat": int(now.timestamp()),
    }
    claims.update(claim_overrides)
    for field in omit:
        claims.pop(field, None)

    resolved_alg = alg or (key.alg if key is not None else "HS256")
    resolved_headers: dict[str, Any] = dict(headers or {})
    if resolved_alg != "none":
        resolved_kid = kid if kid is not None else (key.kid if key is not None else None)
        if resolved_kid is not None:
            resolved_headers.setdefault("kid", resolved_kid)

    if resolved_alg == "none":
        header_obj = {"alg": "none", "typ": "JWT", **resolved_headers}
        return f"{_b64url(header_obj)}.{_b64url(claims)}."

    if resolved_alg == "HS256" and isinstance(signing_key, (bytes, bytearray)):
        header_obj = {"alg": "HS256", "typ": "JWT", **resolved_headers}
        signing_input = f"{_b64url(header_obj)}.{_b64url(claims)}".encode("ascii")
        sig = hmac.new(bytes(signing_key), signing_input, hashlib.sha256).digest()
        sig_b64 = base64.urlsafe_b64encode(sig).decode("ascii").rstrip("=")
        return f"{signing_input.decode('ascii')}.{sig_b64}"

    actual_key: Any = signing_key if signing_key is not None else (key.private_key if key else "")
    return jwt.encode(claims, actual_key, algorithm=resolved_alg, headers=resolved_headers)


class CountingJwksTransport(httpx.MockTransport):
    """MockTransport that counts how many JWKS HTTP calls were made."""

    def __init__(
        self,
        doc_or_callable: dict[str, Any] | Callable[[httpx.Request], httpx.Response],
    ) -> None:
        self.call_count = 0

        def _handler(request: httpx.Request) -> httpx.Response:
            self.call_count += 1
            if callable(doc_or_callable):
                return doc_or_callable(request)
            return httpx.Response(200, json=doc_or_callable)

        super().__init__(_handler)


def jwks_transport(
    doc_or_callable: dict[str, Any] | Callable[[httpx.Request], httpx.Response],
) -> CountingJwksTransport:
    """Create a CountingJwksTransport serving a JWKS dict or custom handler."""
    return CountingJwksTransport(doc_or_callable)
