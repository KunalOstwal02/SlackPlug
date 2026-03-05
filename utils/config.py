"""
Load configuration from config.json (project root) and .env.
Secrets (SLACK_BOT_TOKEN, SLACK_SIGNING_SECRET) come from .env only.
Other settings default from config.json; env vars override (e.g. AGENT_WORKSPACE, AGENT_TIMEOUT).
"""
import json
import os

from dotenv import load_dotenv

load_dotenv()

# Project root: parent of utils/ so config.json lives at project root
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_CONFIG_PATH = os.path.join(_PROJECT_ROOT, "config.json")


def _load_json_config() -> dict:
    if not os.path.isfile(_CONFIG_PATH):
        return {}
    with open(_CONFIG_PATH, "r") as f:
        return json.load(f)


def _env_bool(key: str, default: bool) -> bool:
    val = os.environ.get(key, "").strip().lower()
    if not val:
        return default
    return val in ("1", "true", "yes")


def _env_int(key: str, default: int) -> int:
    val = os.environ.get(key)
    if val is None:
        return default
    try:
        return int(val)
    except ValueError:
        return default


def _env_float(key: str, default: float) -> float:
    val = os.environ.get(key)
    if val is None:
        return default
    try:
        return float(val)
    except ValueError:
        return default


_json = _load_json_config()

# Directory the Cursor agent will run in (null in JSON = project root; env can override)
AGENT_WORKSPACE = os.environ.get("AGENT_WORKSPACE") or _json.get("AGENT_WORKSPACE") or _PROJECT_ROOT

AGENT_TIMEOUT = _env_int("AGENT_TIMEOUT", _json.get("AGENT_TIMEOUT", 30000))
AGENT_PROGRESS_INTERVAL_SECONDS = _env_float(
    "AGENT_PROGRESS_INTERVAL_SECONDS", _json.get("AGENT_PROGRESS_INTERVAL_SECONDS", 15)
)
AGENT_PROGRESS_MAX_UPDATES = _env_int("AGENT_PROGRESS_MAX_UPDATES", _json.get("AGENT_PROGRESS_MAX_UPDATES", 0))
AGENT_PROGRESS_MAX_MESSAGE_LENGTH = _env_int(
    "AGENT_PROGRESS_MAX_MESSAGE_LENGTH", _json.get("AGENT_PROGRESS_MAX_MESSAGE_LENGTH", 2000)
)
AGENT_SHOW_READ_SNIPPET_MAX_CHARS = _env_int(
    "AGENT_SHOW_READ_SNIPPET_MAX_CHARS", _json.get("AGENT_SHOW_READ_SNIPPET_MAX_CHARS", 0)
)
AGENT_SHOW_USER_PROMPT = _env_bool("AGENT_SHOW_USER_PROMPT", _json.get("AGENT_SHOW_USER_PROMPT", False))
AGENT_SHOW_SESSION_INIT = _env_bool("AGENT_SHOW_SESSION_INIT", _json.get("AGENT_SHOW_SESSION_INIT", False))
AGENT_STREAM_PARTIAL_OUTPUT = _env_bool(
    "AGENT_STREAM_PARTIAL_OUTPUT", _json.get("AGENT_STREAM_PARTIAL_OUTPUT", False)
)

QUICK_CMD_TIMEOUT = _env_int("QUICK_CMD_TIMEOUT", _json.get("QUICK_CMD_TIMEOUT", 30))
QUICK_CMD_MAX_OUTPUT_LEN = _env_int("QUICK_CMD_MAX_OUTPUT_LEN", _json.get("QUICK_CMD_MAX_OUTPUT_LEN", 3500))

_blocked = _json.get("QUICK_CMD_BLOCKED", [])
QUICK_CMD_BLOCKED: frozenset[str] = frozenset(_blocked) if isinstance(_blocked, list) else frozenset()

THREAD_SESSIONS_PATH = os.path.join(_PROJECT_ROOT, "thread_sessions.json")

_stop = _json.get("STOP_PHRASES", ["stop", "cancel", "abort", "stop agent", "cancel agent", "abort agent"])
if isinstance(_stop, list):
    STOP_PHRASES = frozenset(_stop)
else:
    STOP_PHRASES = frozenset({"stop", "cancel", "abort", "stop agent", "cancel agent", "abort agent"})
