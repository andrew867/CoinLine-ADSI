"""Observe the complete 16-symbol DTMF alphabet on an isolated synthetic SIP call."""

import argparse
import json
import os
from pathlib import Path
import queue
import subprocess
import threading
from contextlib import contextmanager, nullcontext
import time

from live_api import lab_value
from live_sip_app import terminal


OBSERVER = """
import asyncio
import base64
import json
import os
from websockets.asyncio.client import connect

async def main():
    base = os.environ["ADSI_ARI_URL"].replace("http", "ws", 1)
    authorization = base64.b64encode(("coinline:" + os.environ["ADSI_ARI_PASSWORD"]).encode()).decode()
    async with connect(base + "/ari/events?app=verification&subscribeAll=true",
                       additional_headers={"Authorization": "Basic " + authorization},
                       proxy=None) as socket:
        print("ready", flush=True)
        async with asyncio.timeout(30):
            async for message in socket:
                event = json.loads(message)
                if event["type"] == "ChannelDtmfReceived" and event["channel"]["name"].startswith("PJSIP/lab-"):
                    print(event["digit"], flush=True)
                if event["type"] == "ChannelDestroyed" and event["channel"]["name"].startswith("PJSIP/lab-"):
                    return

asyncio.run(main())
print("observer_closed", flush=True)
"""


@contextmanager
def observe(state=None):
    state = state if state is not None else {}
    process = subprocess.Popen(["docker", "compose", "exec", "-T", "app", "python", "-c", OBSERVER],
                               stdout=subprocess.PIPE, text=True)
    messages = queue.Queue()

    def read():
        for line in process.stdout:
            if line.strip() == 'ready': state['client_ready'] = True
            if line.strip() == 'observer_closed': state['client_close_observed'] = True
            messages.put(line.strip())
        messages.put(None)

    threading.Thread(target=read, daemon=True).start()
    try:
        assert messages.get(timeout=10) == "ready"
        yield messages
    finally:
        if process.poll() is None:
            state['exec_client_terminated'] = True
            process.terminate()
        process.wait(timeout=5)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--condition', choices=('original', 'matched-observer', 'matched-control'), default='original')
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    state = {'condition': args.condition, 'client_ready': False, 'client_close_observed': False,
             'exec_client_terminated': False, 'sent': [], 'observed': [], 'complete': False}
    context = nullcontext(None) if args.condition == 'matched-control' else observe(state)
    try:
      with context as messages, terminal("6502") as call:
        call.display("DEMO BALANCE", lines=["DEMO BALANCE", "Enter lab code", "", ""])
        state['call_started_ns'] = time.monotonic_ns()
        if args.condition != 'original': time.sleep(.8)
        expected = "AD1D1"
        if messages is not None:
            for digit in expected:
                assert messages.get(timeout=4) == digit
        keypad = "0123456789"
        if args.condition == 'original' and lab_value("ADSI_DEMO_PIN", "").startswith("0"):
            keypad = "1234567890"
        if args.condition != 'original':
            assert lab_value('ADSI_DEMO_PIN') != '01234567', 'Use a new synthetic fixture.'
        for digit in keypad + "ABCD*#":
            call.press(digit)
            state['sent'].append(digit)
            if args.condition != 'original': time.sleep(.2)
            if messages is not None:
                received = messages.get(timeout=4)
                state['observed'].append(received)
                assert received == digit
        if args.condition != 'original': time.sleep(.35)
        if messages is not None:
            try:
                unexpected = messages.get(timeout=0.35) if args.condition == 'original' else messages.get_nowait()
            except queue.Empty:
                pass
            else:
                raise AssertionError(f"Unexpected extra keypad event: {unexpected}")
        call.press("hangup")
        assert call.process.wait(timeout=10) == 0
        state['call_ended_ns'] = time.monotonic_ns()
      result = subprocess.run(
        ["docker", "compose", "exec", "-T", "gateway", "asterisk", "-C", "/run/asterisk/asterisk.conf",
         "-rx", "core show channels count"],
        capture_output=True, text=True, timeout=10, check=True,
      )
      assert "0 active channels" in result.stdout, result.stdout
      state['complete'] = True
    finally:
        if args.report:
            args.report.write_text(json.dumps(state, indent=2))
    print("DTMF condition completed with no active channels:", args.condition)


if __name__ == "__main__":
    main()
