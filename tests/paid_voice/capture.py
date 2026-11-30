"""Bounded passive capture for a newly isolated voice fixture namespace."""

import argparse
import os
from pathlib import Path
import select
import socket
import struct
import time


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output')
    parser.add_argument('--seconds', type=int, default=15)
    args = parser.parse_args()
    if not 5 <= args.seconds <= 120:
        parser.error('Capture must be bounded to 5 through 120 seconds.')
    parent = Path(args.output).parent
    parent.mkdir(parents=True, exist_ok=True)
    parent.chmod(0o700)
    os.umask(0o077)
    with socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.htons(3)) as receiver:
        receiver.bind(('eth0', 0))
        with open(args.output, 'xb') as target:
            target.write(struct.pack('<IHHIIII', 0xa1b2c3d4, 2, 4, 0, 0, 65535, 1))
            target.flush()
            print('capture-ready', flush=True)
            end = time.monotonic() + args.seconds
            while time.monotonic() < end:
                if not select.select([receiver], [], [], min(.1, max(0, end-time.monotonic())))[0]:
                    continue
                packet = receiver.recv(65535)
                if len(packet) < 42 or packet[12:14] != b'\x08\x00' or packet[23] != 17:
                    continue
                offset = 14 + 4 * (packet[14] & 15)
                source, destination = struct.unpack_from('!HH', packet, offset)
                if not (5060 in (source, destination) or any(18000 <= p <= 18039 for p in (source, destination))):
                    continue
                timestamp = time.time_ns() // 1000
                target.write(struct.pack('<IIII', timestamp // 1000000, timestamp % 1000000, len(packet), len(packet)))
                target.write(packet)


if __name__ == '__main__':
    main()
