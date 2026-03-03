"""
Cursor agent runner: Popen + stream-json, progress_cb, process_holder for stop.
"""
import json
import logging
import subprocess
import threading
from typing import Callable

from utils import config
from utils.formatting import format_tool_call_message

logger = logging.getLogger(__name__)


def run_cursor_agent(
    prompt: str,
    log: logging.Logger,
    resume_session_id: str | None = None,
    progress_cb: Callable[[str], None] | None = None,
    process_holder: list | None = None,
) -> tuple[str, str | None]:
    """Run local Cursor agent with stream-json; optionally call progress_cb for progress posts.
    If process_holder is a list, process_holder[0] is set to the Popen after spawn so the HTTP handler
    can terminate it when the user sends a stop command in the same thread.
    Returns (result_text, session_id or None).
    """
    cmd = [
        "agent",
        "-p",
        prompt,
        "--trust",
        "-f",
        "--output-format",
        "stream-json",
    ]
    if config.AGENT_STREAM_PARTIAL_OUTPUT:
        cmd.append("--stream-partial-output")
    if resume_session_id:
        cmd.extend(["--resume", resume_session_id])
        log.info("Running Cursor agent with --resume %s", resume_session_id[:8] + "...")
    else:
        log.info("Running Cursor agent (new chat)")

    process = subprocess.Popen(
        cmd,
        cwd=config.AGENT_WORKSPACE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        stdin=subprocess.DEVNULL,
    )
    if process_holder is not None:
        process_holder[0] = process

    result_text = ""
    session_id = None
    stderr_chunks: list[str] = []
    timed_out = False

    def read_stderr():
        if process.stderr:
            for line in process.stderr:
                stderr_chunks.append(line)

    stderr_thread = threading.Thread(target=read_stderr)
    stderr_thread.start()

    def timeout_killer():
        nonlocal timed_out
        try:
            process.wait(timeout=config.AGENT_TIMEOUT)
        except subprocess.TimeoutExpired:
            timed_out = True
            try:
                process.terminate()
            except Exception:
                pass

    timeout_thread = threading.Thread(target=timeout_killer)
    timeout_thread.start()

    try:
        for line in process.stdout or []:
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except (json.JSONDecodeError, TypeError):
                continue

            evt_type = obj.get("type")
            subtype = obj.get("subtype") or ""

            if evt_type == "result" and subtype == "success":
                result_text = obj.get("result") or ""
                session_id = obj.get("session_id") or session_id
                continue
            if evt_type == "system" and subtype == "init" and session_id is None:
                session_id = obj.get("session_id")

            if progress_cb is not None:
                if evt_type == "user":
                    if config.AGENT_SHOW_USER_PROMPT:
                        content = obj.get("message") or {}
                        for part in content.get("content") or []:
                            if part.get("type") == "text" and part.get("text"):
                                raw = (part.get("text") or "").strip()
                                preview = raw[:100] + ("…" if len(raw) > 100 else "")
                                progress_cb(f"Prompt: {preview}")
                                break
                elif evt_type == "system" and subtype == "init":
                    if config.AGENT_SHOW_SESSION_INIT:
                        model = obj.get("model") or "?"
                        cwd = obj.get("cwd") or "?"
                        progress_cb(f"Session started (model: {model}, cwd: {cwd})")
                elif evt_type == "tool_call":
                    msg = format_tool_call_message(obj)
                    if msg:
                        progress_cb(msg)
                elif evt_type == "assistant":
                    content = obj.get("message") or {}
                    for part in content.get("content") or []:
                        if part.get("type") == "text" and part.get("text"):
                            raw = part.get("text") or ""
                            max_chars = 250 if not config.AGENT_STREAM_PARTIAL_OUTPUT else 500
                            text = raw[:max_chars]
                            if text.strip():
                                progress_cb(text.strip() + ("…" if len(raw) > max_chars else ""))
                            break
    finally:
        process.stdout.close()
        timeout_thread.join(timeout=2)
        if process.poll() is None:
            try:
                process.kill()
            except Exception:
                pass
        stderr_thread.join(timeout=1)
        process.wait(timeout=1)

    stderr_str = "".join(stderr_chunks).strip() if stderr_chunks else ""

    if timed_out:
        return (f"Agent ran longer than {config.AGENT_TIMEOUT}s and was stopped.", None)
    if process.returncode != 0:
        return (stderr_str or "Agent failed (non-zero exit).", None)
    if not result_text and not session_id:
        return (stderr_str or "(no output)", None)
    return (result_text or "(no output)", session_id)
