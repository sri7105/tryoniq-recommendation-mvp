"""VTON360 adapter interface (mock preview by default, HTTP worker when configured)."""
from __future__ import annotations

import base64
import os
from uuid import UUID

import httpx

from schemas import Garment

DEFAULT_ANGLES_DEG = [0, 45, 90, 135, 180, 225, 270, 315]


class VtonConfigurationError(RuntimeError):
    """Raised when VTON_PROVIDER=vton360 is selected without VTON360_API_URL."""


class VtonUpstreamError(RuntimeError):
    """Raised when the external VTON360 service fails or times out."""


def get_vton_provider() -> str:
    return (os.getenv("VTON_PROVIDER") or "mock").strip().lower()


def get_vton360_url() -> str:
    return (os.getenv("VTON360_API_URL") or "").strip().rstrip("/")


def run_tryon(
    garment: Garment,
    *,
    user_id: UUID | None = None,
    person_image_base64: str | None = None,
    angles: int = 8,
) -> dict:
    """Execute virtual try-on via mock preview or external VTON360 service."""
    provider = get_vton_provider()
    step = max(1, 360 // max(4, min(angles, 36)))
    angles_deg = list(range(0, 360, step)) if angles != 8 else list(DEFAULT_ANGLES_DEG)

    if provider == "mock":
        return {
            "status": "mock",
            "provider": "mock",
            "garment_id": str(garment.id),
            "garment_name": garment.name,
            "category": garment.category.value,
            "color_hex": garment.color_hex,
            "silhouette": garment.silhouette.value,
            "neckline": garment.neckline.value,
            "sleeve_type": garment.sleeve_type.value,
            "image_url": None,
            "frames_360": [],
            "angles_deg": angles_deg,
            "message": (
                "VTON is mocked behind the VTON360 interface for the MVP; no try-on image "
                "was generated. Set VTON_PROVIDER=vton360 and VTON360_API_URL to connect a GPU worker."
            ),
        }

    if provider != "vton360":
        raise VtonConfigurationError(f"Unsupported VTON_PROVIDER: {provider}")

    base_url = get_vton360_url()
    if not base_url:
        raise VtonConfigurationError("VTON_PROVIDER=vton360 requires VTON360_API_URL to be set")

    if person_image_base64:
        # Validate base64 payload size in memory without logging or persisting it.
        raw = base64.b64decode(person_image_base64, validate=True)
        if len(raw) > 12 * 1024 * 1024:
            del raw
            raise ValueError("person_image_base64 exceeds 12 MB limit")
        del raw

    timeout_s = float(os.getenv("VTON360_TIMEOUT_SECONDS") or "30")
    api_key = (os.getenv("VTON360_API_KEY") or "").strip()
    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    payload = {
        "garment_id": str(garment.id),
        "sku": garment.sku,
        "category": garment.category.value,
        "color_hex": garment.color_hex,
        "silhouette": garment.silhouette.value,
        "garment_image_url": garment.image_url,
        "user_id": str(user_id) if user_id else None,
        "angles_deg": angles_deg,
        "person_image_base64": person_image_base64,
    }
    try:
        with httpx.Client(timeout=timeout_s, trust_env=False) as client:
            resp = client.post(f"{base_url}/tryon", json=payload, headers=headers)
            resp.raise_for_status()
            data = resp.json()
    except httpx.HTTPError as exc:
        raise VtonUpstreamError(f"VTON360 upstream request failed: {exc}") from exc

    frames = data.get("frames_360") or []
    return {
        "status": data.get("status", "ready"),
        "provider": "vton360",
        "garment_id": str(garment.id),
        "garment_name": garment.name,
        "category": garment.category.value,
        "color_hex": garment.color_hex,
        "silhouette": garment.silhouette.value,
        "neckline": garment.neckline.value,
        "sleeve_type": garment.sleeve_type.value,
        "image_url": data.get("image_url") or (frames[0] if frames else None),
        "frames_360": frames,
        "angles_deg": data.get("angles_deg") or angles_deg,
        "message": data.get("message") or "Rendered via VTON360 service.",
    }
