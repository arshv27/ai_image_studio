"""Disk-backed image asset store.

Each saved image gets a short content-addressed ID. The store returns the ID
plus a URL the browser can fetch (`/assets/{id}.png`). The router that mounts
`/assets/...` is responsible for actually serving the bytes.

This is the only place that talks to the filesystem for image bytes — the rest
of the backend passes around `AssetRef` (an id + dimensions) instead of base64.
"""
from __future__ import annotations

import io
import secrets
from dataclasses import dataclass
from pathlib import Path

from PIL import Image

from app.config import get_settings


@dataclass(frozen=True)
class AssetRef:
    """Lightweight handle to a stored image."""
    id: str
    width: int
    height: int

    @property
    def url(self) -> str:
        return f"/assets/{self.id}.png"

    def to_dict(self) -> dict:
        return {"id": self.id, "url": self.url, "width": self.width, "height": self.height}


class AssetStore:
    """Stores PNG bytes on disk and hands out IDs."""

    def __init__(self, root: Path | None = None):
        self.root = root or get_settings().storage_dir
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, asset_id: str) -> Path:
        # Defensive: only allow simple IDs we generated.
        if not asset_id.isalnum() or len(asset_id) > 64:
            raise ValueError(f"invalid asset id: {asset_id!r}")
        return self.root / f"{asset_id}.png"

    def save(self, image: Image.Image) -> AssetRef:
        """Persist a PIL image as PNG, return its AssetRef."""
        asset_id = secrets.token_urlsafe(12).replace("-", "").replace("_", "")[:16]
        path = self._path(asset_id)

        if image.mode not in ("RGB", "RGBA"):
            image = image.convert("RGB")
        image.save(path, format="PNG", optimize=False, compress_level=3)
        return AssetRef(id=asset_id, width=image.width, height=image.height)

    def save_bytes(self, data: bytes) -> AssetRef:
        image = Image.open(io.BytesIO(data))
        image.load()
        return self.save(image)

    def load(self, asset_id: str) -> Image.Image:
        path = self._path(asset_id)
        if not path.exists():
            raise FileNotFoundError(f"asset {asset_id} not found")
        image = Image.open(path)
        image.load()
        return image

    def load_bytes(self, asset_id: str) -> bytes:
        return self._path(asset_id).read_bytes()

    def exists(self, asset_id: str) -> bool:
        try:
            return self._path(asset_id).exists()
        except ValueError:
            return False


_store: AssetStore | None = None


def get_store() -> AssetStore:
    global _store
    if _store is None:
        _store = AssetStore()
    return _store
