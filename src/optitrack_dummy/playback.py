import time
from scapy.all import rdpcap, sendp, get_if_list, conf

CAP_FILE = "propulsion_motive.pcap"
REALTIME = True  # Set to True to preserve original packet timing, False to send as fast as possible
TARGET_IFACE = conf.loopback_name

def replay_pcap(file_path, iface, realtime=True):
    print(f"Loading {file_path}...")
    packets = rdpcap(file_path)
    print(f"Loaded {len(packets)} packets. Replaying on interface: {iface}...")

    if not realtime:
        # Sends all packets immediately back-to-back
        sendp(packets, iface=iface, verbose=False)
    else:
        # Replays packets respecting the original timestamps
        prev_time = None
        for pkt in packets:
            if prev_time is not None:
                delay = float(pkt.time - prev_time)
                if delay > 0:
                    time.sleep(delay)
            
            sendp(pkt, iface=iface, verbose=False)
            prev_time = pkt.time

    print("Replay complete.")

if __name__ == "__main__":
    replay_pcap(CAP_FILE, TARGET_IFACE, realtime=REALTIME)

