"""
Tool-call message formatting: Cursor stream-json → short Slack progress strings.
"""
import os

from utils import config


def format_tool_call_message(event: dict) -> str | None:
    """Build a short status string from a tool_call event for progress posts.
    Handles started and completed for read, write, shell/run, edit, grep, ls, glob, todo, delete, function.
    """
    tool_call = event.get("tool_call") or {}
    subtype = event.get("subtype") or ""
    show_read_snippet = config.AGENT_SHOW_READ_SNIPPET_MAX_CHARS

    def _trunc(s: str, max_len: int = 80) -> str:
        s = str(s)
        return s[:max_len] + "..." if len(s) > max_len else s

    if isinstance(tool_call.get("readToolCall"), dict):
        r = tool_call["readToolCall"]
        args = r.get("args") or {}
        path = args.get("path") or "file"
        if subtype == "completed":
            res = (r.get("result") or {}).get("success") or {}
            total = res.get("totalLines")
            msg = f"Read {path}" + (f" ({total} lines)" if total is not None else "")
            if show_read_snippet > 0:
                content = (res.get("content") or "").strip()
                if content:
                    snippet = content[:show_read_snippet]
                    msg += f"\n```\n{snippet}{'…' if len(content) > show_read_snippet else ''}\n```"
            return msg
        return f"Reading {path}"

    if isinstance(tool_call.get("writeToolCall"), dict):
        w = tool_call["writeToolCall"]
        args = w.get("args") or {}
        path = args.get("path") or "file"
        if subtype == "completed":
            res = (w.get("result") or {}).get("success") or {}
            lines = res.get("linesCreated")
            if lines is not None:
                return f"Wrote {os.path.basename(path)} ({lines} lines)"
            return f"Wrote {os.path.basename(path)}"
        return f"Writing {path}"

    if isinstance(tool_call.get("shellToolCall"), dict):
        s = tool_call["shellToolCall"]
        args = s.get("args") or {}
        cmd = args.get("command") or args.get("commandLine") or "command"
        if subtype == "completed":
            res = (s.get("result") or {}).get("success")
            if res is not None:
                exit_code = res.get("exitCode")
                out = res.get("stdout") or res.get("output") or ""
                err = res.get("stderr") or ""
                msg = f"Shell exit {exit_code}" if exit_code is not None else "Shell completed"
                if out or err:
                    preview = (out or err).strip()[:200]
                    if preview:
                        msg += f"\n```\n{preview}{'…' if len((out or err).strip()) > 200 else ''}\n```"
                return msg
            return "Shell completed"
        return f"Shell: {_trunc(cmd, 80)}"

    if isinstance(tool_call.get("runToolCall"), dict):
        r = tool_call["runToolCall"]
        args = r.get("args") or {}
        cmd = args.get("command") or args.get("commandLine") or "command"
        if subtype == "completed":
            res = (r.get("result") or {}).get("success")
            if res is not None:
                exit_code = res.get("exitCode")
                out = res.get("stdout") or res.get("output") or ""
                err = res.get("stderr") or ""
                msg = f"Exit {exit_code}" if exit_code is not None else "Command completed"
                if out or err:
                    preview = (out or err).strip()[:200]
                    if preview:
                        msg += f"\n```\n{preview}{'…' if len((out or err).strip()) > 200 else ''}\n```"
                return msg
            return "Command completed"
        return f"Running: {_trunc(cmd, 80)}"

    if isinstance(tool_call.get("editToolCall"), dict):
        e = tool_call["editToolCall"]
        args = e.get("args") or {}
        path = args.get("path") or "file"
        if subtype == "completed":
            ok = (e.get("result") or {}).get("success") is not None
            return f"Edited {path}" if ok else f"Edit failed: {path}"
        return f"Editing {path}"

    if isinstance(tool_call.get("grepToolCall"), dict):
        g = tool_call["grepToolCall"]
        args = g.get("args") or {}
        pattern = args.get("pattern") or "?"
        path = args.get("path") or "."
        if subtype == "completed":
            res = (g.get("result") or {}).get("success")
            if res and isinstance(res.get("workspaceResults"), dict):
                first = next(iter(res["workspaceResults"].values()), {})
                total = (first.get("content") or {}).get("totalMatchedLines")
                if total is not None:
                    return f"Grep found {total} matches in {path}"
            return f"Grep completed in {path}"
        return f"Grep: {_trunc(pattern, 40)} in {path}"

    if isinstance(tool_call.get("lsToolCall"), dict):
        ls = tool_call["lsToolCall"]
        args = ls.get("args") or {}
        path = args.get("path") or "."
        if subtype == "completed":
            res = (ls.get("result") or {}).get("success")
            if res:
                root = res.get("directoryTreeRoot") or {}
                nf = len(root.get("childrenFiles") or [])
                nd = len(root.get("childrenDirs") or [])
                return f"Listed {path}: {nf} files, {nd} dirs"
            return f"List failed: {path}"
        return f"List: {path}"

    if isinstance(tool_call.get("globToolCall"), dict):
        gl = tool_call["globToolCall"]
        args = gl.get("args") or {}
        pattern = args.get("globPattern") or "*"
        target = args.get("targetDirectory") or "."
        if subtype == "completed":
            res = (gl.get("result") or {}).get("success")
            if res is not None:
                total = res.get("totalFiles")
                if total is not None:
                    return f"Glob found {total} files in {target}"
            return f"Glob completed in {target}"
        return f"Glob: {_trunc(pattern, 40)} in {target}"

    if isinstance(tool_call.get("todoToolCall"), dict):
        t = tool_call["todoToolCall"]
        args = t.get("args") or {}
        merge = args.get("merge") or False
        todos = args.get("todos") or []
        if subtype == "completed":
            res = (t.get("result") or {}).get("success")
            return "Todos updated" if res else "Todo update failed"
        return f"Todo: {'merge' if merge else 'create'} {len(todos)} todos"

    if isinstance(tool_call.get("updateTodosToolCall"), dict):
        u = tool_call["updateTodosToolCall"]
        args = u.get("args") or {}
        merge = args.get("merge") or False
        todos = args.get("todos") or []
        if subtype == "completed":
            res = (u.get("result") or {}).get("success")
            return "Todos updated" if res else "Todo update failed"
        return f"Update todos: {'merge' if merge else 'create'} {len(todos)} todos"

    if isinstance(tool_call.get("deleteToolCall"), dict):
        d = tool_call["deleteToolCall"]
        args = d.get("args") or {}
        path = args.get("path") or "file"
        if subtype == "completed":
            res = d.get("result") or {}
            if res.get("success") is not None:
                return f"Deleted {path}"
            rej = res.get("rejected") or {}
            reason = rej.get("reason") or "rejected"
            return f"Delete rejected: {path} ({reason})"
        return f"Delete: {path}"

    if isinstance(tool_call.get("function"), dict):
        name = tool_call["function"].get("name") or "tool"
        if subtype == "completed":
            return f"Completed: {name}"
        return f"Running tool: {name}"

    for key in (
        "readToolCall", "writeToolCall", "shellToolCall", "runToolCall", "editToolCall",
        "grepToolCall", "lsToolCall", "globToolCall", "todoToolCall", "updateTodosToolCall",
        "deleteToolCall", "function",
    ):
        if tool_call.get(key) is not None:
            return f"Completed: {key}" if subtype == "completed" else f"Running: {key}"
    return "Running tool…"
