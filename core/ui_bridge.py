import contextlib
import sys
import threading

_confirm_handler = None
_output_handler = None
_utility_handler = None
_exec_lock = threading.Lock()


def set_confirm_handler(handler):
    """Registers a GUI confirmation callback fn(prompt: str) -> bool (None restores CLI input)."""
    global _confirm_handler
    _confirm_handler = handler


def set_utility_handler(handler):
    """Registers a GUI utility callback fn(kind: str, value: int) for in-app timer/stopwatch."""
    global _utility_handler
    _utility_handler = handler


def launch_utility_in_ui(kind, value=0):
    """Routes timer/stopwatch to the running Nexus GUI if registered; returns True if handled."""
    if _utility_handler is not None:
        _utility_handler(kind, int(value or 0))
        return True
    return False


def set_output_handler(handler):
    """Registers a global output callback fn(text: str) for GUI log/chat panels."""
    global _output_handler
    _output_handler = handler


def confirm_action(prompt, label="Confirm (yes/no): "):
    """
    Asks the user to confirm a sensitive action.
    Uses the registered GUI handler if present; otherwise falls back to terminal input().
    """
    if _confirm_handler is not None:
        return bool(_confirm_handler(prompt))

    if prompt:
        print(prompt)
    return input(label).lower().strip() == "yes"


class _CallbackWriter:
    """Thread-local stdout stream wrapper that forwards live print/stream chunks to callbacks."""

    def __init__(self, on_chunk=None):
        self._on_chunk = on_chunk

    def write(self, text):
        if not text:
            return 0
        if self._on_chunk is not None:
            self._on_chunk(text)
        elif _output_handler is not None:
            _output_handler(text)
        return len(text)

    def flush(self):
        pass

    def isatty(self):
        return False


def run_command_with_capture(command, on_chunk=None):
    """Runs process_command(command) synchronously while streaming stdout chunks to on_chunk."""
    from core.command_handler import process_command

    writer = _CallbackWriter(on_chunk)
    with _exec_lock:
        if on_chunk is not None or _output_handler is not None:
            with contextlib.redirect_stdout(writer):
                return process_command(command)
        return process_command(command)


def run_command_async(command, on_chunk=None, on_done=None, on_error=None):
    """
    Executes process_command(command) on a background daemon thread so a GUI never freezes.
    Returns the started Thread object.
    """
    def _worker():
        try:
            should_continue = run_command_with_capture(command, on_chunk=on_chunk)
            if on_done is not None:
                on_done(should_continue)
        except Exception as exc:
            if on_error is not None:
                on_error(exc)
            elif on_chunk is not None:
                on_chunk(f"\nNexus: Unexpected error: {exc}\n")

    thread = threading.Thread(target=_worker, daemon=True)
    thread.start()
    return thread
