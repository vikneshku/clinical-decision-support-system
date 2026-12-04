"""Central medical image manifest loader.

Serves the downloaded illustration library (app/static/images/) as a single
source of truth for symptom/organ -> local image filename. Educational use
only — images never influence clinical predictions.
"""

from __future__ import annotations

import json
import logging
import os
import re
import threading
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)

_STATIC_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "static", "images")
_MANIFEST_PATH = os.path.join(_STATIC_DIR, "manifest.json")

_lock = threading.Lock()
_manifest: Optional[dict] = None
_normalized_keys: Optional[Dict[str, str]] = None


def _normalize(key: str) -> str:
    """Lowercase and collapse spaces/hyphens to underscores for stable matching."""
    return re.sub(r"[\s\-]+", "_", key.strip().lower())


def load_manifest(force: bool = False) -> dict:
    """Load (and cache) manifest.json. Returns {} if the file is missing."""
    global _manifest, _normalized_keys
    with _lock:
        if _manifest is not None and not force:
            return _manifest
        if not os.path.isfile(_MANIFEST_PATH):
            logger.warning("Image manifest not found at %s", _MANIFEST_PATH)
            _manifest = {}
            _normalized_keys = {}
            return _manifest
        try:
            with open(_MANIFEST_PATH, "r", encoding="utf-8") as fh:
                _manifest = json.load(fh)
        except (OSError, json.JSONDecodeError) as exc:
            logger.error("Failed to load image manifest: %s", exc)
            _manifest = {}
        # Build normalized lookup: mapping keys + search aliases -> mapping key
        keys: Dict[str, str] = {}
        for key in (_manifest.get("mappings") or {}):
            keys[_normalize(key)] = key
        for alias, target in (_manifest.get("search_aliases") or {}).items():
            keys.setdefault(_normalize(alias), target)
        _normalized_keys = keys
        return _manifest


def image_url(filename: str) -> Optional[str]:
    """Public URL for a local image file, or None if the file does not exist."""
    if not filename:
        return None
    path = os.path.join(_STATIC_DIR, os.path.basename(filename))
    if not os.path.isfile(path):
        return None
    return f"/static/images/{os.path.basename(filename)}"


def resolve_key(query: str) -> Optional[str]:
    """Resolve a free-text query (symptom, organ, or alias) to a mapping key."""
    if not query:
        return None
    manifest = load_manifest()
    if not manifest:
        return None
    norm = _normalize(query)
    # Direct mapping key
    if norm in (manifest.get("mappings") or {}):
        return norm
    # Search alias -> mapping key
    target = (_normalized_keys or {}).get(norm)
    if target and target in (manifest.get("mappings") or {}):
        return target
    return None


def image_for_query(query: str) -> Optional[str]:
    """Resolve a free-text query to a served image URL, or None if unmapped."""
    key = resolve_key(query)
    if not key:
        logger.info("No image mapping for query %r (will use neutral fallback)", query)
        return None
    manifest = load_manifest()
    filename = (manifest.get("mappings") or {}).get(key)
    return image_url(filename)


def image_for_symptom(symptom_id: str) -> Optional[str]:
    """Resolve a stable symptom ID (underscored) to a served image URL."""
    return image_for_query(symptom_id or "")


def missing_mappings() -> Dict[str, str]:
    """Logged missing mappings from the manifest (never invented)."""
    manifest = load_manifest()
    return dict(manifest.get("missing") or {})


def library_summary() -> dict:
    """Counts for diagnostics / tests."""
    manifest = load_manifest()
    images = manifest.get("images") or {}
    return {
        "total_images": len(images),
        "mappings": len(manifest.get("mappings") or {}),
        "missing": len(manifest.get("missing") or {}),
        "base_path": manifest.get("base_path", "/static/images/"),
    }
