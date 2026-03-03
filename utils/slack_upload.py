"""
File upload to Slack thread (e.g. post video).
"""
import logging
import os

logger = logging.getLogger(__name__)


def upload_file_to_thread(
    client,
    channel: str,
    thread_ts: str | None,
    file_path: str,
    initial_comment: str | None = None,
) -> bool:
    """Upload a file (e.g. video) to the given Slack channel/thread. Returns True on success.
    client: Slack Web API client (e.g. app.client from Bolt).
    """
    path = os.path.abspath(file_path)
    if not os.path.isfile(path):
        return False
    try:
        client.files_upload_v2(
            channel=channel,
            file=path,
            filename=os.path.basename(path),
            title=os.path.basename(path),
            initial_comment=initial_comment or "📎 File",
            thread_ts=thread_ts,
        )
        return True
    except Exception:
        logger.exception("File upload failed")
        return False
