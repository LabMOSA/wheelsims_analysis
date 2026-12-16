"""Provide logging for printing logs in Godot."""

from dataclasses import dataclass

MAX_LENGTH = 1000  # characters


@dataclass
class State:
    """Module state, to save the log buffer."""

    the_log: str = ""


state = State()


def log(text: str) -> None:
    """Print text to console and add it to get_log() buffer."""
    print(text)
    state.the_log += str(text)
    state.the_log += "\n"


def get_log() -> str:
    """Return the log added since last call to get_log()."""
    if len(state.the_log) > MAX_LENGTH:
        state.the_log = "[...]" + state.the_log[-MAX_LENGTH:]
    retval = state.the_log
    state.the_log = ""
    return retval
