"""
Thread session store: Slack thread_ts → Cursor session_id for --resume.
Persists to disk at config.THREAD_SESSIONS_PATH.
"""
import json
import os
import threading

import logging

from utils import config

logger = logging.getLogger(__name__)

_store_lock = threading.Lock()


def _load_thread_sessions() -> dict[str, str]:
    """Load thread_ts -> session_id from disk. Returns {} if missing or invalid."""
    with _store_lock:
        if not os.path.isfile(config.THREAD_SESSIONS_PATH):
            return {}
        try:
            with open(config.THREAD_SESSIONS_PATH, "r") as f:
                data = json.load(f)
            return data if isinstance(data, dict) else {}
        except (json.JSONDecodeError, OSError):
            return {}


def _save_thread_sessions(data: dict[str, str]) -> None:
    """Persist thread_ts → session_id map to THREAD_SESSIONS_PATH."""
    with _store_lock:
        try:
            with open(config.THREAD_SESSIONS_PATH, "w") as f:
                json.dump(data, f, indent=0)
        except OSError:
            logger.exception("Failed to save thread_sessions.json")


def get_session_id_for_thread(thread_ts: str) -> str | None:
    """Return stored Cursor session_id for this Slack thread_ts, or None."""
    return _load_thread_sessions().get(thread_ts)


def set_session_id_for_thread(thread_ts: str, session_id: str) -> None:
    """Store Cursor session_id for this Slack thread so the next message can use --resume."""
    data = _load_thread_sessions()
    data[thread_ts] = session_id
    _save_thread_sessions(data)


def clear_session_id_for_thread(thread_ts: str) -> None:
    """Remove stored session for this thread (e.g. after resume failed)."""
    data = _load_thread_sessions()
    data.pop(thread_ts, None)
    _save_thread_sessions(data)
