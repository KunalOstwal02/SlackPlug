"""
Slack Bolt event handlers: app_mention (extract prompt → stop? → post video? → quick command? → agent).
"""
import logging
import os
import re
import threading

from utils import config
from utils import session_store
from utils import slack_upload
from utils import worker
from utils import quick_commands
from utils import thread_state

logger = logging.getLogger(__name__)

_app = None


def install_handlers(app) -> None:
    """Register app_mention and message handlers on the Bolt app. Call once after creating the app."""
    global _app
    _app = app
    app.event("app_mention")(handle_mention)
    app.event("message")(handle_message)


def handle_mention(event, say, logger):
    user = event["user"]
    text = event["text"]
    channel = event["channel"]

    prompt = re.sub(r"^<@[\w]+>\s*", "", text).strip()
    if not prompt:
        say(
            text="Send a task after the mention, e.g. `@AgentSmith add unit tests for login` or `@AgentSmith post video /path/to/video.mp4`",
            channel=channel,
            thread_ts=event.get("thread_ts"),
        )
        return

    logger.info("Received from %s: %s", user, prompt)
    thread_ts = event.get("thread_ts") or event["ts"]
    client = _app.client

    prompt_lower = prompt.strip().lower()
    if prompt_lower in config.STOP_PHRASES or (
        len(prompt_lower) <= 25 and any(prompt_lower.startswith(p) for p in ("stop", "cancel", "abort"))
    ):
        proc = thread_state.get_process_for_thread(thread_ts)
        if proc is not None:
            try:
                proc.terminate()
            except Exception:
                pass
            thread_state.mark_stopped_by_user(thread_ts)
            thread_state.unregister_process_holder(thread_ts)
            say(text="Agent stopped.", channel=channel, thread_ts=thread_ts)
        else:
            say(text="No agent is running in this thread.", channel=channel, thread_ts=thread_ts)
        return

    file_path = None
    if re.match(r"^(?:post\s+video|upload\s+video)\s+", prompt, re.IGNORECASE):
        path_part = re.sub(r"^(?:post\s+video|upload\s+video)\s+", "", prompt, flags=re.IGNORECASE).strip()
        path_part = path_part.strip("'\"`")
        file_path = os.path.join(config.AGENT_WORKSPACE, path_part) if not os.path.isabs(path_part) else path_part
    elif "path:" in prompt and re.search(r"post\s+(?:the\s+)?video", prompt, re.IGNORECASE):
        match = re.search(r"path:\s*[`'\"]?([^\s`'\"]+)[`'\"]?", prompt, re.IGNORECASE)
        if match:
            path_part = match.group(1).strip()
            file_path = path_part if os.path.isabs(path_part) else os.path.join(config.AGENT_WORKSPACE, path_part)

    if file_path is not None:
        if slack_upload.upload_file_to_thread(client, channel, thread_ts, file_path, initial_comment="📹 Video"):
            say(text="✅ Video posted.", channel=channel, thread_ts=thread_ts)
        else:
            say(
                text=f"❌ Could not post file. Check that the path exists: `{file_path}`",
                channel=channel,
                thread_ts=thread_ts,
            )
        return

    quick = quick_commands.get_quick_command(prompt)
    if quick is not None:
        cmd, err = quick
        if err is not None:
            say(text=f"❌ {err}", channel=channel, thread_ts=thread_ts)
            return
        stdout, stderr, returncode = quick_commands.run_quick_command(cmd, config.AGENT_WORKSPACE)
        out = stdout.strip() or "(no output)"
        if stderr.strip():
            out += f"\n\nstderr:\n```\n{stderr.strip()}\n```"
        if returncode is not None and returncode != 0:
            out = f"Exit code {returncode}\n\n" + out
        if len(out) > config.QUICK_CMD_MAX_OUTPUT_LEN:
            out = out[: config.QUICK_CMD_MAX_OUTPUT_LEN] + "\n… (truncated)"
        say(
            text=f"⚡ **Quick command** (ran in `AGENT_WORKSPACE`):\n```\n{out}\n```",
            channel=channel,
            thread_ts=thread_ts,
        )
        return

    resume_session_id = session_store.get_session_id_for_thread(thread_ts)
    say(
        text="Running this in the local Cursor agent… I'll reply here when it's done.",
        channel=channel,
        thread_ts=thread_ts,
    )
    t = threading.Thread(
        target=worker.run_agent_and_reply,
        args=(client, channel, thread_ts, prompt, resume_session_id),
        daemon=True,
    )
    t.start()


def handle_message(event, say, logger):
    if "local-agent-channel" in event.get("channel_name", ""):
        handle_mention(event, say, logger)
