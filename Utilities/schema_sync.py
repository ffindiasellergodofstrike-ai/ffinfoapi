"""Runtime schema synchronization diagnostics.

The application imports this module during startup.  Schema synchronization is
optional, so the API must remain usable when no manifest is configured.
"""

from __future__ import annotations

import json
import os
import sys
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


_STATUS_LOCK = threading.Lock()
_STATUS: dict[str, Any] | None = None


class SchemaSync:
    """Expose the current schema synchronization state to the Flask app."""

    def __init__(self, status: dict[str, Any]) -> None:
        self._status = status

    def status(self) -> dict[str, Any]:
        with _STATUS_LOCK:
            return dict(self._status)


def _initial_status() -> dict[str, Any]:
    manifest_url = os.getenv("SCHEMA_SYNC_MANIFEST_URL")
    target_release = os.getenv("FREE_FIRE_RELEASE_VERSION", "OB55")
    fallback_release = os.getenv("FREE_FIRE_FALLBACK_RELEASE_VERSION", "OB54")
    return {
        "status": "disabled" if not manifest_url else "not_configured",
        "manifest_configured": bool(manifest_url),
        "target_release": target_release,
        "fallback_release": fallback_release,
        "target_release_active": False,
        "fallback_active": True,
        "active_version": fallback_release,
    }


def initialize_schema_sync() -> SchemaSync:
    """Initialize schema diagnostics without requiring a manifest at startup."""
    global _STATUS
    with _STATUS_LOCK:
        if _STATUS is None:
            _STATUS = _initial_status()
        return SchemaSync(_STATUS)


def _write_diagnostic(event: str, **fields: Any) -> None:
    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "event": event,
        **fields,
    }
    line = json.dumps(record, separators=(",", ":"), default=str)
    log_dir = Path(os.getenv("SCHEMA_SYNC_LOG_DIR", ".schema-sync"))
    try:
        log_dir.mkdir(parents=True, exist_ok=True)
        with (log_dir / "schema-sync.log").open("a", encoding="utf-8") as log_file:
            log_file.write(line + "\n")
    except OSError as error:
        print(
            f"[schema-sync] unable to write diagnostic log: {error}; event={event}",
            file=sys.stderr,
        )


def report_runtime_error(route: str, error: BaseException) -> None:
    """Record a sanitized application error without exposing request data."""
    _write_diagnostic(
        "runtime_error",
        route=route,
        error_type=type(error).__name__,
        error=str(error),
    )


if __name__ == "__main__":
    print(json.dumps(initialize_schema_sync().status(), indent=2))
