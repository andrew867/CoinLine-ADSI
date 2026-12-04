"""Check the real PCMU guard frame and voice-between-screens call on a disposable gateway."""

import argparse
import json
import queue
import subprocess
import threading
from uuid import uuid4

from coinline_adsi import audio
from live_emu_ingress import expect_event, press, read_messages


# Capture only outgoing RTP metadata in the explicitly selected synthetic
# gateway namespace. No packet payload, address or caller data is emitted.
OBSERVER = r'''
import json, socket, struct
s = socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.htons(3))
print('{"ready":true}', flush=True)
while True:
    packet, address = s.recvfrom(65536)
    if address[2] != socket.PACKET_OUTGOING or len(packet) < 54 or packet[12:14] != b'\x08\x00':
        continue
    ip = packet[14:]
    ihl = (ip[0] & 15) * 4
    if ip[9] != 17 or len(ip) < ihl + 20:
        continue
    source, dest, length, _ = struct.unpack_from('!HHHH', ip, ihl)
    if not 18100 <= source <= 18139 or 18100 <= dest <= 18139:
        continue
    rtp = ip[ihl + 8:ihl + length]
    if len(rtp) < 12 or rtp[0] != 0x80 or rtp[1] & 127 != 0:
        continue
    seq, stamp, ssrc = struct.unpack_from('!HII', rtp, 2)
    pcm = rtp[12:]
    if len(pcm) == 160:
        print(json.dumps({'seq': seq, 'stamp': stamp, 'ssrc': ssrc,
                          'active': any(x not in (0xff, 0x7f) for x in pcm)}), flush=True)
'''


def contiguous(left, right):
    return left["ssrc"] == right["ssrc"] and (right["seq"] - left["seq"]) % 65536 == 1 and (right["stamp"] - left["stamp"]) % (1 << 32) == 160


def runs(packets):
    result = []
    index = 0
    while index < len(packets):
        if not packets[index]["active"]:
            index += 1
            continue
        begin = index
        while index + 1 < len(packets) and packets[index + 1]["active"] and contiguous(packets[index], packets[index + 1]):
            index += 1
        tail = index + 1 < len(packets) and not packets[index + 1]["active"] and contiguous(packets[index], packets[index + 1])
        result.append((index - begin + 1, tail))
        index += 1
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gateway", required=True, help="Dedicated synthetic emulator gateway container")
    parser.add_argument("--image", required=True, help="Standalone handset image")
    parser.add_argument("--observer-image", required=True, help="Local Python app image")
    args = parser.parse_args()
    network = f"container:{args.gateway}"
    observer_name = "coinline-tail-capture-" + uuid4().hex[:10]
    handset_name = "coinline-tail-handset-" + uuid4().hex[:10]
    observer = subprocess.Popen(["docker", "run", "--rm", "--name", observer_name, "--network", network,
                                 "--user", "0", "--cap-add", "NET_RAW", "--entrypoint", "python",
                                 args.observer_image, "-u", "-c", OBSERVER], stdout=subprocess.PIPE, text=True)
    packets = []
    capture = queue.Queue()
    reader = threading.Thread(target=read_messages, args=(observer, capture), daemon=True)
    reader.start()
    handset = None
    try:
        assert capture.get(timeout=60) == {"ready": True}, "Passive metadata observer did not start."
        handset = subprocess.Popen(["docker", "run", "--rm", "-i", "--name", handset_name, "--network", network,
                                    "-e", "ADSI_EMULATOR_PEER_ONLY=1", "-e", "ADSI_TERMINAL_VOICE_INPUT_ONLY=1",
                                    args.image, "127.0.0.1:5069", "interactive", "2374"], stdin=subprocess.PIPE,
                                   stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        messages = queue.Queue()
        threading.Thread(target=read_messages, args=(handset, messages), daemon=True).start()
        for line, choice in (("COINLINE INFOLINE", "1"), ("NEWS", "0"), ("COINLINE INFOLINE", "k6")):
            expect_event(messages, lambda e: e.get("valid") and e.get("line") == line and e.get("mode") == "voice", line)
            press(handset, choice)
        expect_event(messages, lambda e: e.get("valid") and e.get("session") is False and e.get("mode") == "voice", "release")
        assert handset.wait(timeout=30) == 0
        reports = []
        while (event := messages.get(timeout=5)) is not None:
            if "sip_status" in event:
                reports.append(event)
        report, = reports
        assert report["sip_status"] == 200 and report["passed"], report
        frames = [bytes.fromhex(e["frame"]) for e in report["events"] if e.get("valid")]
        assert len(frames) >= 5 and any(len(frame) >= 160 for frame in frames), "No long live frame observed."
        assert sum(e.get("digit") == "D" for e in report["events"]) == len(frames)
    finally:
        for process, name in ((handset, handset_name), (observer, observer_name)):
            if process is not None and process.poll() is None:
                subprocess.run(["docker", "stop", "--time", "1", name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
                process.wait(timeout=15)
        reader.join(timeout=5)
        while not capture.empty():
            item = capture.get_nowait()
            if item and "seq" in item:
                packets.append(item)
    active = runs(packets)
    expected = [(len(audio.bell202(frame)) + 319) // 320 for frame in frames]
    # Each actual FSK burst must have its complete contiguous 20 ms silent
    # successor, rather than the silence of a later CAS after an idle gap.
    index = 0
    for count in expected:
        while index < len(active) and active[index][0] != count:
            index += 1
        assert index < len(active) and active[index][1], (expected, active)
        index += 1
    print(json.dumps({"valid_frames": len(frames), "largest_frame_bytes": max(map(len, frames)),
                      "rtp_packets": len(packets), "fsk_active_packet_counts": expected,
                      "complete_silent_postroll_per_fsk": True, "navigation_and_release": True}))


if __name__ == "__main__":
    main()
