"""
Quick commands: run shell in AGENT_WORKSPACE without starting the Cursor agent.
"""
import subprocess

from utils import config


def get_quick_command(prompt: str) -> tuple[list[str] | str, bool] | None:
    """If prompt is a quick command (list files, pwd, git status, or "run: <cmd>"), return (cmd, shell).
    cmd is list for fixed commands (shell=False), or str for "run: ..." (shell=True). Otherwise return None.
    """
    pl = prompt.strip().lower()
    if pl.startswith("run:") or pl.startswith("cmd:"):
        rest = prompt.strip()[4:].strip()
        if rest:
            return (rest, True)
        return None
    if pl in ("ls", "ls -la", "ls -l", "dir") or pl == "list files" or ("list files" in pl and len(pl) < 50):
        return (["ls", "-la"], False)
    if pl in ("pwd", "current directory", "what's my cwd", "where am i", "cwd"):
        return (["pwd"], False)
    if pl == "git status" or pl.startswith("git status"):
        return (["git", "status"], False)
    if pl == "git diff" or pl.startswith("git diff"):
        return (["git", "diff"], False)
    return None


def run_quick_command(cmd: list[str] | str, shell: bool, cwd: str) -> tuple[str, str, int | None]:
    """Run command in cwd; return (stdout, stderr, returncode). Timeout QUICK_CMD_TIMEOUT."""
    try:
        r = subprocess.run(
            cmd,
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=config.QUICK_CMD_TIMEOUT,
            shell=shell,
        )
        return (r.stdout or "", r.stderr or "", r.returncode)
    except subprocess.TimeoutExpired:
        return ("", f"Command timed out after {config.QUICK_CMD_TIMEOUT}s.", None)
    except FileNotFoundError as e:
        return ("", str(e), None)
    except Exception as e:
        return ("", str(e), None)
