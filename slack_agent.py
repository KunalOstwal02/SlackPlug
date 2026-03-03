"""
Slack → local Cursor agent bridge. See README.md for full documentation.

Entrypoint: run with `python slack_agent.py`. Loads config, creates Bolt/Flask apps,
registers handlers, and serves /slack/events on port 3000.
"""
from utils import config  # noqa: F401 - load .env and config.json
import os
from flask import Flask, request
from slack_bolt import App
from slack_bolt.adapter.flask import SlackRequestHandler

from utils.handlers import install_handlers

app = App(token=os.environ["SLACK_BOT_TOKEN"])
flask_app = Flask(__name__)
handler = SlackRequestHandler(app)
install_handlers(app)


@flask_app.route("/slack/events", methods=["POST"])
def slack_events():
    """Single endpoint for Slack Events API: URL verification challenge and event delivery."""
    body = request.get_json(silent=True) or {}
    print("🔥 Incoming request type:", body.get("type"))  # Debug
    try:
        return handler.handle(request)
    except Exception as e:
        print(f"❌ Handler error: {e}")
        import traceback
        traceback.print_exc()
        return {"error": str(e)}, 500


if __name__ == "__main__":
    flask_app.run(host="0.0.0.0", port=3000)
