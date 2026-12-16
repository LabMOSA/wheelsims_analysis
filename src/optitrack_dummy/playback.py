"""Stream a UDP flow of propulsion data to simulate Motive."""

import time

from scapy.all import conf, rdpcap, sendp

CAP_FILE = "propulsion_motive.pcap"
REALTIME = True  # True to preserve original timing, False to send ASAP.
TARGET_IFACE = conf.loopback_name


def replay_pcap(filename, iface, realtime=True):
    """
    Replay a pcap acquisition.

    Parameters
    ----------
    filename
        Path to the pcap file.
    iface
        Target interface as requested by scapy.
    realtime
        Optional. True to respect original packet timing, False to dump as fast
        as possible. Default is True.

    """
    print(f"Loading {filename}...")
    packets = rdpcap(filename)
    print(f"Loaded {len(packets)} packets. Replaying on interface: {iface}...")

    if not realtime:
        # Sends all packets immediately back-to-back
        sendp(packets, iface=iface, verbose=False)
    else:
        # Replays packets respecting the original timestamps
        prev_time = None
        for pkt in packets:
            # Pause before sending the next packet
            if prev_time is None:
                prev_time = pkt.time
            else:
                delay = float(pkt.time - prev_time)
                if delay > 0:
                    time.sleep(delay)
                prev_time = pkt.time

            # Send the packet
            sendp(pkt, iface=iface, verbose=False)

    print("Replay complete.")


if __name__ == "__main__":
    while True:
        replay_pcap(CAP_FILE, TARGET_IFACE, realtime=REALTIME)
