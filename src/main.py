"""
Main entry point to launch commands from Godot.

This script listens for JSON strings of this form:
    {
        "id": str,
        "command": str,
        "kwargs": dict[str, Any]
    }

where command is a key of COMMAND_MAPPING, kwargs are the arguments sent to
the function in COMMAND_MAPPING, and id is any unique ID, that serves to match
the returned value to its caller.

Command "close" is reserved for closing the python bridge.

The script returns values using JSON strings of this form:
    {
        "id": str,
        "value": Any
    }

where id is the same as it was received, and value is the function's
return value.

This script needs to receive at least one command each TIMEOUT seconds,
otherwise it assumes the Godot app has crashed and it quits. Use command
"ping" with no arguments to maintain the connection alive.

"""

print("--------------------")
print(" WheelSims Analysis ")
print("--------------------")
print("Importing Python Modules...")

# ruff: disable[E402]
# because we want the text to appear in the console without delay
import os
import time
import traceback
from collections.abc import Callable
from itertools import cycle

import biofeedback
import biofeedback_pushrim_kinetics as bf_pk
import data_logging
import text_logging
from python_bridge import GODOT_TO_PYTHON_PORT, IP, Receiver, sender

# ruff: enable[E402]

# Characters to cycle when we receive a command
SPINNER = cycle("|/-\\")

# UDP Timeout before quitting (in seconds)
TIMEOUT = 1.0


def _test(arg1: int, arg2: int) -> list:
    """Answer to test command (unit test)."""
    time.sleep(1)
    return [arg1, arg2, 1, 2, 3]


def _ping() -> None:
    """Answer to ping command."""
    return


COMMAND_MAPPING: dict[str, Callable] = {
    "test": _test,
    "ping": _ping,
    "get_log": text_logging.get_log,
    "biofeedback_kinematics": biofeedback.biofeedback_kinematics,
    "biofeedback_stop": biofeedback.biofeedback_stop,
    "biofeedback_pushrim_kinetics_connect": bf_pk.connect,
    "biofeedback_pushrim_kinetics_process": bf_pk.process,
    "start_logging": data_logging.start_log,
    "create_trial": data_logging.create_trial,
    "data_logging": data_logging.save_data,
    "end_trial": data_logging.end_trial,
    "end_logging": data_logging.end_log,
}


if __name__ == "__main__":
    # Create the receiver
    receiver = Receiver(ip=IP, port=GODOT_TO_PYTHON_PORT, timeout=TIMEOUT)
    # Send "ready" to Godot
    sender.send({"id": "ready", "value": None})
    text_logging.log("Ready.")

    stay_in_loop = True
    # Listening Godot requests
    while True:
        # Read the next command
        command_dict = receiver.receive()
        if command_dict is None:
            # Timeout, we need to quit.
            text_logging.log("Connection lost.")
            break
        print(next(SPINNER), end="\r", flush=True)
        command = command_dict["command"]
        kwargs = command_dict["kwargs"]
        command_id = command_dict["id"]

        if command == "close":
            # Close now
            text_logging.log("Closing.")
            break

        # Execute the command
        try:
            return_value = COMMAND_MAPPING[command](**command_dict["kwargs"])
        except Exception:
            return_value = None
            text_logging.log("======================")
            text_logging.log(
                f"Exception in command {command} with kwargs {kwargs}."
            )
            traceback.print_exc()

        # Send back the return value
        sender.send({"id": command_id, "value": return_value})

    os._exit(0)
