"""IO.CTX.O7: local terminal events with no request, ledger or exception values."""
from datetime import datetime, timezone
import sys


_MESSAGES = {
    "service.ready": "Local HTTP listener ready.",
    "service.error": "Request failed. Check local service and storage.",
    "ai.disabled": "No receipt model configured. Use manual entry.",
    "ai.receipt_failed": "Receipt draft failed. Check local runtime. Manual entry remains available.",
    "ai.busy": "Inference already in progress. Retry later.",
    "ai.lookup_failed": "Keyword expansion failed. Check local runtime. Only local sources are used.",
    "backup.published": "Verified SQLite snapshot published.",
    "backup.failed": "Snapshot operation failed. Check disk space and list available backups.",
    "recovery.restored": "Restored a database from a verified snapshot. Check recent changes.",
    "recovery.failed": "Storage check failed. Stop the service and inspect recovery copies.",
}


def report(event):
    """Emit a single allowlisted message. A closed terminal must never block a save."""
    if event not in _MESSAGES or sys.stderr is None:
        return
    stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    try:
        print(f"{stamp} O7 {event} {_MESSAGES[event]}", file=sys.stderr, flush=True)
    except (OSError, ValueError):
        pass
