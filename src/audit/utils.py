"""Audit logging utilities."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any

from src.config import settings

_AUDIT_LOGGER = logging.getLogger("audit")
_CONFIGURED = False


def _configure_logger() -> None:
    global _CONFIGURED
    if _CONFIGURED:
        return

    log_path = Path(settings.audit_log_path)
    if log_path.parent:
        log_path.parent.mkdir(parents=True, exist_ok=True)

    handler = RotatingFileHandler(
        log_path,
        maxBytes=settings.audit_log_max_bytes,
        backupCount=settings.audit_log_backup_count,
    )
    handler.setFormatter(logging.Formatter("%(message)s"))

    _AUDIT_LOGGER.setLevel(logging.INFO)
    _AUDIT_LOGGER.addHandler(handler)
    _AUDIT_LOGGER.propagate = False
    _CONFIGURED = True


def log_audit_event(
    action: str,
    status: str,
    *,
    tenant_id: str | None = None,
    actor_id: str | None = None,
    target_id: str | None = None,
    details: dict[str, Any] | None = None,
) -> None:
    _configure_logger()

    payload: dict[str, Any] = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "action": action,
        "status": status,
    }
    if tenant_id is not None:
        payload["tenant_id"] = str(tenant_id)
    if actor_id is not None:
        payload["actor_id"] = str(actor_id)
    if target_id is not None:
        payload["target_id"] = str(target_id)
    if details:
        payload["details"] = details

    _AUDIT_LOGGER.info(json.dumps(payload, separators=(",", ":"), sort_keys=True))
