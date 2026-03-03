# SlackPlug

**Set once. Mention. Done.** — A Slack bot that forwards messages to the **Cursor CLI agent** on your machine. No extra steps after setup: you mention the bot, it runs the agent and replies in the thread. Post videos or files the same way.

## Features

- **Mention → agent runs** — `@AgentSmith <task>` runs the Cursor agent and replies in the same thread.
- **Thread continuity** — Replies in the same thread resume the chat; new threads start fresh. State in `thread_sessions.json`.
- **Post files** — `@AgentSmith post video <path>` (paths relative to `AGENT_WORKSPACE` or absolute).
- **Another project** — Set `AGENT_WORKSPACE` in `.env` to run the agent in a different repo.
- **Quick commands** — `ls`, `pwd`, `git status`, or `run: <cmd>` run in the workspace and post output; no agent.
- **Progress** — Optional status updates in-thread (tool calls, snippets). Disable with `AGENT_PROGRESS_INTERVAL_SECONDS=0`. More options in config.

## Prerequisites

- **Python 3.10+**
- **Cursor CLI** ([install](https://cursor.com/docs/cli/overview)) — ensure `agent` is on your `PATH`
- **ngrok** (or another tunnel) to expose your local server to Slack
- A **Slack workspace** where you can create an app

## Installation

1. Clone or copy this repo.
2. Create a virtual environment and install dependencies:

   ```bash
   pip install slack-bolt flask python-dotenv
   ```

3. Copy `.env.example` to `.env` and fill in your Slack token, signing secret, and (optionally) `AGENT_WORKSPACE`. Do not commit `.env`; it is listed in `.gitignore`. See [Configuration](#configuration).

## Slack app setup

1. Go to [api.slack.com/apps](https://api.slack.com/apps) → **Create New App** → **From scratch**. Name it (e.g. **AgentSmith**) and pick your workspace.
2. **OAuth & Permissions** → **Bot Token Scopes** → Add:
   - `chat:write`
   - `app_mentions:read`
   - `files:write` (required for posting videos/files)
3. **Event Subscriptions** → **Enable Events** → **On**.
4. **Request URL**: Leave blank until ngrok is running (see [Running](#running)). Then set it to `https://YOUR_NGROK_URL/slack/events`.
5. Under **Subscribe to bot events**, add **App mention** (`app_mentions:read`) if not already there. Save.
6. **Install App to Workspace** and copy the **Bot User OAuth Token** (`xoxb-...`).
7. **Basic Information** → **App Credentials** → copy the **Signing Secret**.
8. In a channel, run `/invite @YourAppName` so the bot can be mentioned.

## Configuration

- **config.json** — Default values for agent timeouts, progress options, quick commands, and stop phrases. You can edit this file to change defaults. Set `AGENT_WORKSPACE` to `null` to use the project directory, or a path string to use another directory.
- **.env** — Secrets and overrides. Copy `.env.example` to `.env` and set the required variables. Any key in config.json can be overridden by an environment variable (e.g. `AGENT_WORKSPACE`, `AGENT_TIMEOUT`). Example:

```env
SLACK_BOT_TOKEN=xoxb-your-bot-token
SLACK_SIGNING_SECRET=your-signing-secret
AGENT_WORKSPACE=/path/to/your/project
```

Never commit `.env` (it contains secrets). The repo’s `.gitignore` excludes `.env` so it will not be added by `git add .`.

| Variable | Description |
|----------|-------------|
| `SLACK_BOT_TOKEN` | Bot User OAuth Token from Slack (OAuth & Permissions). |
| `SLACK_SIGNING_SECRET` | Signing Secret from Basic Information → App Credentials. |
| `AGENT_WORKSPACE` | Directory the Cursor agent runs in (default: this repo’s directory). |
| `AGENT_TIMEOUT` | Max seconds per agent run (default: `30000`). |
| `AGENT_PROGRESS_INTERVAL_SECONDS` | Min seconds between progress posts in Slack (default: `15`; set to `0` to disable). |
| `AGENT_PROGRESS_MAX_UPDATES` | Max progress messages per run (default: `0` = no cap). |
| `AGENT_PROGRESS_MAX_MESSAGE_LENGTH` | Max length per progress message; longer messages are truncated (default: `2000`). |
| `AGENT_SHOW_READ_SNIPPET_MAX_CHARS` | If &gt; 0, show first N chars of read file content in progress (default: `0` = off). |
| `AGENT_SHOW_USER_PROMPT` | If `true`, post a short "Prompt: …" line at run start. |
| `AGENT_SHOW_SESSION_INIT` | If `true`, post "Session started (model, cwd)" at run start. |
| `AGENT_STREAM_PARTIAL_OUTPUT` | If `true`, use `--stream-partial-output` for character-level assistant streaming. |
| `QUICK_CMD_TIMEOUT` | Timeout in seconds for quick commands (default: `30`). |
| `QUICK_CMD_MAX_OUTPUT_LEN` | Max length of quick-command output posted to Slack (default: `3500`). |

## Running

1. Start the local server:

   ```bash
   python slack_agent.py
   ```

   The app listens on `http://0.0.0.0:3000`.

2. In another terminal, start ngrok:

   ```bash
   ngrok http 3000
   ```

   Copy the **HTTPS** URL (e.g. `https://abc123.ngrok-free.app`).

3. In Slack: **Event Subscriptions** → **Request URL** → set to `https://YOUR_NGROK_URL/slack/events` → **Save**. The URL should verify (green check).

4. In a channel where the bot is invited, try: `@AgentSmith list files in the project root`.

## Commands and chat behavior

All commands are sent by mentioning the bot, e.g. `@AgentSmith <command>`.

### Run a task (Cursor agent)

| What you send | What happens |
|---------------|--------------|
| `@AgentSmith <task>` | The bot runs the Cursor agent with your task in `AGENT_WORKSPACE`, posts progress updates (if enabled), then posts the final result in the same thread. Example: `@AgentSmith list files in the project root`. |

- **Same thread** → Replies in the **same Slack thread** resume the same Cursor chat (`--resume`). Use this to continue a conversation (e.g. “now add tests for that”).
- **New thread or top-level message** → Starts a **new** Cursor chat. Session is stored per Slack thread in `thread_sessions.json`.

### Stop the agent

While an agent is running in a thread, you can stop it from the **same thread**:

| What you send | What happens |
|---------------|---------------|
| `@AgentSmith stop` | Terminates the running agent in that thread and replies “Agent stopped.” |
| `@AgentSmith cancel` | Same as stop. |
| `@AgentSmith abort` | Same as stop. |
| `@AgentSmith stop agent` / `cancel agent` / `abort agent` | Same as stop. |
| Short phrases starting with *stop*, *cancel*, or *abort* (e.g. `please stop`, `stop the agent`, up to 25 chars) | Treated as stop. |

If no agent is running in that thread, the bot replies: “No agent is running in this thread.”

### Post a video or file into the thread

Upload a file (e.g. a captured video) from your machine into the Slack thread. Paths are relative to `AGENT_WORKSPACE` unless absolute.

| What you send | What happens |
|---------------|---------------|
| `@AgentSmith post video <path>` | Uploads the file at `<path>` into the thread. Example: `@AgentSmith post video temp/capture.mp4`. |
| `@AgentSmith upload video <path>` | Same as “post video”. |
| `@AgentSmith post the video at path: <path>` | Same; path can be in backticks or quotes. Example: `@AgentSmith post the video at path: /home/user/videos/out.mp4`. |

On success the bot replies “✅ Video posted.” On failure it replies with an error and the path used.

### Quick commands (no agent)

Simple commands run **directly in your shell** in `AGENT_WORKSPACE` — no Cursor agent, so they finish in seconds instead of minutes.

| What you send | What runs |
|---------------|-----------|
| `@AgentSmith list files` / `list files in the project` / `ls` / `ls -la` | `ls -la` |
| `@AgentSmith pwd` / `current directory` / `cwd` | `pwd` |
| `@AgentSmith git status` | `git status` |
| `@AgentSmith git diff` | `git diff` |
| `@AgentSmith run: <any command>` or `cmd: <any command>` | Your command (e.g. `run: ls -la`, `run: git log -1`) |

Output is posted as "⚡ Quick command" in the thread. Commands time out after `QUICK_CMD_TIMEOUT` seconds (default 30); long output is truncated to `QUICK_CMD_MAX_OUTPUT_LEN` chars (default 3500). Use quick commands for basic shell tasks; use a normal `@AgentSmith <task>` when you want the agent to reason or edit code.

### Other behavior

| Situation | What happens |
|-----------|--------------|
| **Empty mention** (`@AgentSmith` with nothing after it) | Bot replies with a short hint: send a task or use “post video …”. |
| **Agent busy** | Only one agent run per Slack thread at a time. If you send another task in the same thread while one is running, the bot replies “⏳ Agent busy for this thread. Try again shortly.” |
| **Progress updates** | While the agent runs, the bot can post status messages (tool calls, exit codes and output snippets, assistant text) in the thread. Use the optional env vars above to show prompt/session init or read snippets (e.g. “Reading README.md”, “Writing summary.txt”). Rate and count are controlled by `AGENT_PROGRESS_INTERVAL_SECONDS` and `AGENT_PROGRESS_MAX_UPDATES`; set interval to `0` to disable. |

## Authorizations and responding from Slack

When the agent needs **approval** or **user input** (e.g. confirm a command, answer a question), the Cursor CLI in print/stream mode does not expose a dedicated "input required" event in `stream-json`, and the bridge runs the agent with stdin closed and `-f` (auto-approve). So you **cannot currently respond from Slack** (e.g. type "yes" or a reply and have it sent to the agent).

**Workarounds:**

- Run tasks that need approval or interactive input **locally** in Cursor (or in a terminal with the CLI).
- Use **pre-approved permissions** so the agent does not prompt: configure `~/.cursor/cli-config.json` (or `/.cursor/cli.json`) with `permissions.allow` / `permissions.deny` for the actions you want auto-approved. See [Cursor CLI permissions](https://cursor.com/docs/cli/reference/permissions).

If the agent run fails or times out and you suspect it was waiting for input, run the same task locally.

## Usage summary

- **Run a task**: `@AgentSmith <your task>` (e.g. *add unit tests for login*, *refactor the auth module*). The bot replies in the same thread when the agent finishes.
- **Continue the conversation**: Reply in the **same thread** with another `@AgentSmith ...` message; the agent resumes the previous chat for that thread.
- **New conversation**: Send a **new top-level** message (or start a new thread); the bot starts a new Cursor chat.
- **Stop the agent**: In the same thread, send `@AgentSmith stop` (or `cancel` / `abort`).
- **Post a video/file**:  
  `@AgentSmith post video /path/to/video.mp4`  
  or  
  `@AgentSmith post the video at path: /path/to/video.mp4`  
  Paths are relative to `AGENT_WORKSPACE` unless absolute.

## Files

| File | Purpose |
|------|---------|
| `slack_agent.py` | Entrypoint: creates Bolt/Flask apps, registers handlers, serves `/slack/events`. Run with `python slack_agent.py`. |
| `config.json` | Default values for AGENT_*, QUICK_CMD_*, STOP_PHRASES; edit to change defaults. |
| `utils/config.py` | Loads `.env` and `config.json`; env vars override JSON. Exposes constants to the app. |
| `utils/` | Package: session store, thread state, quick commands, tool formatting, agent runner, Slack upload, worker, handlers. |
| `.env` | Your secrets and `AGENT_WORKSPACE`; copy from `.env.example`. Do not commit (see `.gitignore`). |
| `thread_sessions.json` | Created at runtime; maps Slack thread IDs to Cursor session IDs for resume. |

## Troubleshooting

- **Request URL doesn’t verify**: Ensure `SLACK_SIGNING_SECRET` in `.env` matches the value in Slack (Basic Information → App Credentials). Use the **HTTPS** ngrok URL and the path `/slack/events`.
- **Bot doesn’t reply**: Check the terminal running `python slack_agent.py` for errors. Ensure the Cursor CLI is installed (`agent about` in a terminal).
- **Agent “stuck”**: The agent runs in a background thread; long tasks can take several minutes. If it times out, increase `AGENT_TIMEOUT` or run the task locally.
- **“Agent busy for this thread”**: Only one agent run per Slack thread at a time; wait for the current run to finish or post in a different thread.
- **“No agent is running in this thread”**: You sent a stop/cancel/abort command but there was no agent run for that thread (e.g. it already finished, or you’re in a different thread). Send the stop command in the **same thread** where you started the task.
