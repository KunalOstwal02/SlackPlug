"""
Background worker: per-thread lock, run_cursor_agent, post result or skip if user stopped.
"""
import logging
import subprocess
import time

from utils import config
from utils import session_store
from utils import thread_state
from utils.agent_runner import run_cursor_agent

logger = logging.getLogger(__name__)


def run_agent_and_reply(
    client,
    channel: str,
    thread_ts: str | None,
    prompt: str,
    resume_session_id: str | None = None,
) -> None:
    """Background worker: run Cursor agent and post result to Slack. Holds per-thread lock, registers
    process_holder for stop-from-chat, calls run_cursor_agent, handles resume retry, posts final result
    unless user requested stop (then skip to avoid duplicate "Agent stopped.").
    client: Slack Web API client (e.g. app.client from Bolt).
    """
    lock = thread_state.get_thread_run_lock(thread_ts or "")
    if not lock.acquire(blocking=False):
        client.chat_postMessage(
            channel=channel,
            thread_ts=thread_ts,
            text="⏳ Agent busy for this thread. Try again shortly.",
        )
        return

    last_progress_time = [0.0]
    progress_count = [0]
    process_holder: list = [None]
    thread_state.register_process_holder(thread_ts or "", process_holder)

    def progress_cb(message: str) -> None:
        if config.AGENT_PROGRESS_INTERVAL_SECONDS <= 0:
            return
        if config.AGENT_PROGRESS_MAX_UPDATES > 0 and progress_count[0] >= config.AGENT_PROGRESS_MAX_UPDATES:
            return
        now = time.monotonic()
        if now - last_progress_time[0] < config.AGENT_PROGRESS_INTERVAL_SECONDS:
            return
        last_progress_time[0] = now
        progress_count[0] += 1
        if config.AGENT_PROGRESS_MAX_MESSAGE_LENGTH > 0 and len(message) > config.AGENT_PROGRESS_MAX_MESSAGE_LENGTH:
            message = message[: config.AGENT_PROGRESS_MAX_MESSAGE_LENGTH] + "\n… (truncated)"
        try:
            client.chat_postMessage(
                channel=channel,
                thread_ts=thread_ts,
                text=f"Agent: {message}",
            )
        except Exception:
            logger.exception("Progress post failed")

    try:
        logger.info("Agent started for: %s", prompt[:80])
        progress = progress_cb if config.AGENT_PROGRESS_INTERVAL_SECONDS > 0 else None
        output_text, session_id = run_cursor_agent(
            prompt, logger, resume_session_id, progress_cb=progress, process_holder=process_holder
        )

        if resume_session_id and session_id is None:
            logger.info("Resume failed for thread %s, retrying as new chat", thread_ts)
            session_store.clear_session_id_for_thread(thread_ts or "")
            last_progress_time[0] = 0.0
            progress_count[0] = 0
            output_text, session_id = run_cursor_agent(
                prompt, logger, resume_session_id=None, progress_cb=progress, process_holder=process_holder
            )

        logger.info("Agent finished")
        if session_id and thread_ts:
            session_store.set_session_id_for_thread(thread_ts, session_id)

        max_len = 3500
        output = output_text or "(no output)"
        if len(output) > max_len:
            output = output[:max_len] + "\n… (truncated)"
        response = f"🤖 **Cursor agent result:**\n```\n{output}\n```"
    except subprocess.TimeoutExpired:
        response = f"❌ Agent ran longer than {config.AGENT_TIMEOUT}s and was stopped. Increase `AGENT_TIMEOUT` or run the task locally."
    except FileNotFoundError:
        response = "❌ `agent` CLI not found. Install Cursor CLI: https://cursor.com/docs/cli/overview"
    except Exception as e:
        logger.exception("Agent failed")
        response = f"❌ Local agent failed: {str(e)}"
    finally:
        lock.release()
        thread_state.unregister_process_holder(thread_ts or "")
        if thread_state.pop_stopped_by_user(thread_ts or ""):
            return
        client.chat_postMessage(channel=channel, thread_ts=thread_ts, text=response)
