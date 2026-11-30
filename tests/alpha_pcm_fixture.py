"""Export a deterministic long SDC frame for independent native receive tests."""

import argparse
import hashlib
import json
from pathlib import Path

from coinline_adsi import audio, wire


LINES = ["SYNTHETIC LONG FRAME", "01234567890123456789", "ABCDEFGHIJKLMNOPQRST", "98765432109876543210"]
CHOICES = [(f"Action {n}", str(n)) for n in range(1, 7)]


def vectors():
    frame = wire.finish_in_voice(wire.screen(LINES, CHOICES))
    assert 240 <= len(frame) <= wire.PAYLOAD_LIMIT + 4
    assert frame[1] == len(frame) - 3 and sum(frame) % 256 == 0
    gap = bytes(audio.RATE)
    start = gap + audio.cas() + gap + audio.bell202(wire.CONNECT) + gap
    burst = audio.bell202(frame)
    end = gap + audio.cas() + gap + audio.bell202(wire.RELEASE) + gap
    # Remove signal energy for exactly one 20 ms span in the centre of the
    # encoded burst; total sample count and subsequent timing are unchanged.
    offset = (len(burst) // 2 // 320) * 320
    interrupted = burst[:offset] + bytes(320) + burst[offset + 320:]
    return frame, {"long-frame.pcm": start + burst + end, "long-frame-gap.pcm": start + interrupted + end}, (len(start) + offset) // 2


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="Existing ignored directory for new fixture files")
    parser.add_argument("--verify", action="store_true", help="Pass both vectors through the selected standalone Compose terminal")
    args = parser.parse_args()
    frame, waveforms, gap_start = vectors()
    record = {"format": "s16le mono", "sample_rate": audio.RATE, "frame": frame.hex(), "frame_bytes": len(frame),
              "expected_lines": LINES, "expected_softkeys": CHOICES, "expected_mode": "voice",
              "gap_start_sample": gap_start, "gap_sample_count": 160, "vectors": {}}
    for name, waveform in waveforms.items():
        with (args.output / name).open("xb") as output:
            output.write(waveform)
        record["vectors"][name] = {"samples": len(waveform) // 2, "sha256": hashlib.sha256(waveform).hexdigest()}
    if args.verify:
        from check_pcm import decode
        clean = decode(waveforms["long-frame.pcm"])
        expected = [wire.CONNECT.hex(), frame.hex(), wire.RELEASE.hex()]
        valid = [event for event in clean["events"] if event.get("valid")]
        # The generic PCM CLI's summary flag specifically requires a LAB
        # screen. This fixture qualifies the actual decoded frame sequence,
        # viewport, key labels and release rather than that LAB-only flag.
        assert [event["frame"] for event in valid] == expected, clean
        assert valid[1]["lines"] == LINES and valid[1]["mode"] == "voice" and valid[1]["session"], clean
        assert valid[1]["softkeys"] == [label for label, _ in CHOICES] and not valid[-1]["session"], clean
        damaged = decode(waveforms["long-frame-gap.pcm"])
        assert not any(event.get("valid") and (event.get("frame") == frame.hex() or event.get("line") == LINES[0])
                       for event in damaged["events"]), damaged
        record["standalone_verified"] = True
    with (args.output / "vectors.json").open("x", encoding="utf-8", newline="\n") as output:
        json.dump(record, output, indent=2)
        output.write("\n")
    print(f"Exported {len(frame)} byte long frame and one 20 ms gap control; native and physical qualification are separate.")


if __name__ == "__main__":
    main()
