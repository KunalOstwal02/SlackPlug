"""
Per-thread run lock and process registry for the agent worker.
One agent run per Slack thread at a time; stop command looks up process by thread_ts and terminates it.
"""
import threading

_thread_run_locks: dict[str, threading.Lock] = {}
_thread_run_locks_lock = threading.Lock()
_thread_processes: dict[str, list] = {}
_thread_processes_lock = threading.Lock()
_thread_stopped_by_user: dict[str, bool] = {}


def get_thread_run_lock(thread_ts: str) -> threading.Lock:
    """Per-thread lock so only one agent run per thread at a time."""
    with _thread_run_locks_lock:
        if thread_ts not in _thread_run_locks:
            _thread_run_locks[thread_ts] = threading.Lock()
        return _thread_run_locks[thread_ts]


def register_process_holder(thread_ts: str, process_holder: list) -> None:
    """Register the process holder for this thread so stop command can terminate the process."""
    with _thread_processes_lock:
        _thread_processes[thread_ts] = process_holder


def unregister_process_holder(thread_ts: str) -> None:
    """Remove process holder for this thread."""
    with _thread_processes_lock:
        _thread_processes.pop(thread_ts, None)


def get_process_for_thread(thread_ts: str):
    """Return the Popen for the given thread, or None."""
    with _thread_processes_lock:
        process_holder = _thread_processes.get(thread_ts)
        if process_holder and len(process_holder) > 0:
            return process_holder[0]
        return None


def mark_stopped_by_user(thread_ts: str) -> None:
    """Mark that the user requested stop for this thread (worker will skip final post)."""
    with _thread_processes_lock:
        _thread_stopped_by_user[thread_ts] = True


def pop_stopped_by_user(thread_ts: str) -> bool:
    """Return and clear the stopped-by-user flag for this thread."""
    return _thread_stopped_by_user.pop(thread_ts, False)
