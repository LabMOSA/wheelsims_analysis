"""Calculations for pushrim kinetics biofeedback."""

from dataclasses import dataclass
from typing import Any

import kineticstoolkit as ktk
import numpy as np
from kineticstoolkit_extensions import pushrimkinetics as pk
from nextwheel import NextWheel

import text_logging
from nextwheel_dummy import NextWheel as NextWheelDummy

TIME_SPAN = 5  # Number of seconds to show on the rolling plot
TOTAL_TIME_SPAN = 10  # Number of seconds to remember for data processing
N_POINTS = 300  # Number of points in the rolling plot

N_PUSHES = 3  # Number of pushes to calculate on
RESAMPLE_FREQUENCY = 240  # Resample everything to this freq before processing


@dataclass
class PushrimKineticsBiofeedback:
    """Contains the NextWheel instance and processing methods."""

    # The NextWheel instance
    nw: NextWheel | NextWheelDummy = NextWheelDummy()

    # The baseline TimeSeries, to be constructed progressively
    baseline = ktk.TimeSeries(
        time=np.arange(360),
        data={
            "Forces": np.zeros((360, 4)) * np.nan,
            "Moments": np.zeros((360, 4)) * np.nan,
            "Angle": np.deg2rad(np.arange(360)),
            "HighestMz": np.ones((360,)) * 99999,
        },
    )

    # Functions
    def connect(self, ip: str) -> None:
        """
        Connect to the NextWheel.

        Parameters
        ----------
        ip
            IP address of the NextWheel, or "dummy" to simulate a wheel that
            sends prerecorded data.
        """
        text_logging.log("Connecting to NextWheel: " + ip)
        if ip == "dummy":
            self.nw = NextWheelDummy()
        else:
            self.nw = NextWheel(ip)
            self.nw.start_streaming()

    def process(self) -> dict:
        """Process data and send back to Godot, called regularly."""
        nextwheel_data = self.nw.fetch()
        return calculate_pushrim_kinetics_biofeedback(nextwheel_data)


# %% Public interface for main.py

# Create the instance
pkb = PushrimKineticsBiofeedback()


def connect(ip: str) -> None:
    """Connect to the NextWheel."""
    pkb.connect(ip)


def process(**kwargs) -> dict:
    """Run the process once."""
    return pkb.process()


# %% Processing functions


def calculate_pushrim_kinetics_biofeedback(
    data: dict[str, ktk.TimeSeries], *, show_plot: bool = False
) -> dict[str, Any]:
    """
    Calculate pushrim kinetics biofeedback.

    Parameters
    ----------
    data
        Dictionary of TimeSeries as returned by NextWheel.fetch().
    show_plot
        Optional. True to show a plot of the processed data.

    Returns
    -------
    dict[str, Any]
        A dictionary with those keys:
        - "Fpeak": the calculated peak force over the last pushes, or 0.0 if
          there were not enough pushes.
        - "Ftot": the Ftot curve, in newton.

    """
    # Default output
    out: dict[str, Any] = {
        "Fpeak": 0.0,
        "FtotCurve": [0 for _ in range(N_POINTS)],
    }

    print("is there data")
    # Return if no data
    if len(data["Analog"].time) == 0:
        return out

    # Keep the last seconds
    print("get last seconds")
    if data["Analog"].time[-1] - TOTAL_TIME_SPAN > data["Analog"].time[0]:
        data["Analog"] = data["Analog"].get_ts_after_time(
            data["Analog"].time[-1] - TOTAL_TIME_SPAN
        )

    # Resample
    print("resample 1")
    data["Analog"].resample(RESAMPLE_FREQUENCY, in_place=True)
    print("resample 2")
    data["Encoder"].resample(
        data["Analog"].time, extrapolate=True, in_place=True
    )
    ts = data["Analog"].merge(data["Encoder"])

    # Process kinetics

    # Update baseline
    indexes = np.argsort(np.abs(ts.data["Moments"][:, 2]))
    for i in indexes[0 : int(len(indexes) / 4)]:  # Take the lowest Mz quarter.
        angle_deg = int(np.rad2deg(ts.data["Angle"][i])) % 360
        if np.abs(ts.data["Moments"][i, 2]) < np.abs(
            pkb.baseline.data["HighestMz"][angle_deg]
        ):
            # This is a better data. take it instead.
            pkb.baseline.data["HighestMz"][angle_deg] = ts.data["Moments"][
                i, 2
            ]
            pkb.baseline.data["Forces"][angle_deg] = ts.data["Forces"][i]
            pkb.baseline.data["Moments"][angle_deg] = ts.data["Moments"][i]

    ts = pk.remove_offsets(ts, pkb.baseline.fill_missing_samples(0))

    ts.data["Ftot"] = np.sqrt(np.sum(ts.data["Forces"] ** 2, axis=1))

    try:
        ts = ktk.cycles.detect_cycles(
            ts,
            "Ftot",
            event_names=("push", "recovery"),
            thresholds=(10, 5),
            min_durations=(0.1, 0.2),
        )
    except IndexError:  # no cycle detected
        pass

    # Calculate parameters
    Fpeak: list[float] = []
    n_pushes = ts.count_events("push")
    if n_pushes >= N_PUSHES:
        for i_push in range(n_pushes - N_PUSHES, n_pushes):
            subts = ts.get_ts_between_events(
                "push", "recovery", i_push, i_push
            )
            Fpeak.append(np.max(subts.data["Ftot"]))

    if len(Fpeak) == 0:
        out["Fpeak"] = 0.0
    else:
        out["Fpeak"] = np.mean(Fpeak)

    # Show only what is needed
    ts = ts.get_ts_after_time(data["Analog"].time[-1] - TIME_SPAN)

    final_frequency = float(N_POINTS) / (ts.time[-1] - ts.time[0])
    ts.resample(final_frequency, in_place=True)

    ts.data["Ftot"][ts.isnan("Ftot")] = 0.0

    out["FtotCurve"] = ts.data["Ftot"].tolist()

    if show_plot:
        ts.plot(["Forces", "Ftot"])

    return out
