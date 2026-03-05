"""
Quick commands: run shell in AGENT_WORKSPACE without starting the Cursor agent.

User-supplied ``run: <cmd>`` input is parsed with shlex (no shell interpretation)
and validated against a configurable blocklist before execution.
"""
import logging
import shlex
import subprocess

from utils import config

logger = logging.getLogger(__name__)

_BLOCKED_COMMANDS: frozenset[str] = frozenset({
    "rm", "rmdir", "mkfs", "dd",
    "sudo", "su", "doas",
    "chmod", "chown", "chgrp",
    "kill", "killall", "pkill",
    "shutdown", "reboot", "halt", "poweroff", "init",
    "mount", "umount",
    "fdisk", "parted",
    "iptables", "nft", "ufw",
    "useradd", "userdel", "usermod", "groupadd", "passwd",
    "crontab", "at",
    "nohup", "setsid", "disown",
    "curl", "wget", "nc", "ncat", "socat", "ssh", "scp", "rsync", "ftp", "sftp",
    "python", "python3", "perl", "ruby", "node", "bash", "sh", "zsh", "fish", "dash",
    "env", "xargs", "exec",
    "tee",
})


def _sanitize_user_command(raw: str) -> tuple[list[str] | None, str | None]:
    """Parse and validate a user-supplied ``run:``/``cmd:`` string.

    Returns (argv, None) on success or (None, reason) on rejection.
    """
    try:
        argv = shlex.split(raw)
    except ValueError as exc:
        return None, f"Could not parse command: {exc}"

    if not argv:
        return None, "Empty command."

    base = argv[0].rsplit("/", 1)[-1].lower()

    if base in _BLOCKED_COMMANDS or base in config.QUICK_CMD_BLOCKED:
        return None, f"Blocked command: `{base}` is not allowed via quick commands."

    return argv, None


def get_quick_command(prompt: str) -> tuple[list[str], str | None] | None:
    """If *prompt* is a quick command return ``(argv, error_or_none)``.

    Built-in commands (ls, pwd, git status/diff) always return a safe argv.
    ``run:``/``cmd:`` commands are parsed with shlex and validated; if
    validation fails the returned argv is ``[]`` and the second element is an
    error string that the caller should post back to Slack.
    """
    pl = prompt.strip().lower()
    if pl.startswith("run:") or pl.startswith("cmd:"):
        rest = prompt.strip()[4:].strip()
        if not rest:
            return None
        argv, err = _sanitize_user_command(rest)
        if err is not None:
            return ([], err)
        return (argv, None)
    if pl in ("ls", "ls -la", "ls -l", "dir") or pl == "list files" or ("list files" in pl and len(pl) < 50):
        return (["ls", "-la"], None)
    if pl in ("pwd", "current directory", "what's my cwd", "where am i", "cwd"):
        return (["pwd"], None)
    if pl == "git status" or pl.startswith("git status"):
        return (["git", "status"], None)
    if pl == "git diff" or pl.startswith("git diff"):
        return (["git", "diff"], None)
    return None


def run_quick_command(cmd: list[str], cwd: str) -> tuple[str, str, int | None]:
    """Run *cmd* (argv list, never shell) in *cwd*. Returns (stdout, stderr, returncode)."""
    try:
        r = subprocess.run(
            cmd,
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=config.QUICK_CMD_TIMEOUT,
            shell=False,
        )
        return (r.stdout or "", r.stderr or "", r.returncode)
    except subprocess.TimeoutExpired:
        return ("", f"Command timed out after {config.QUICK_CMD_TIMEOUT}s.", None)
    except FileNotFoundError as e:
        return ("", str(e), None)
    except Exception as e:
        return ("", str(e), None)
