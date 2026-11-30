"""Isolated ordinary voice fixture using the existing ARI media bridge."""

import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timezone
import math
import os
import struct

from fastapi import FastAPI, WebSocket
from fastapi.responses import JSONResponse

from coinline_adsi.asterisk import Gateway


def stamp():
    return datetime.now(timezone.utc).isoformat()


class ObservedSocket:
    """Count received samples without retaining caller audio."""

    def __init__(self, socket, gateway):
        self.socket = socket
        self.gateway = gateway
        self.record = None

    def __getattr__(self, name):
        return getattr(self.socket, name)

    async def receive_json(self):
        event = await self.socket.receive_json()
        call = self.gateway.pending.get(event.get("channel_id"))
        if call:
            self.record = self.gateway.records.get(call.channel_id)
        return event

    async def receive(self):
        message = await self.socket.receive()
        data = message.get("bytes")
        if data and self.record is not None:
            values = [v[0] for v in struct.iter_unpack("<h", data)]
            self.record["uplink_samples"] += len(values)
            self.record["uplink_nonzero_samples"] += sum(v != 0 for v in values)
        return message


class VoiceGateway(Gateway):
    def __init__(self):
        super().__init__(os.environ["ADSI_ARI_URL"], os.environ["ADSI_ARI_PASSWORD"], self.voice, limit=1)
        self.records = {}
        self.duration = int(os.environ.get("PAID_VOICE_MAX_SECONDS", "60"))
        if not 5 <= self.duration <= 120:
            raise ValueError("Set a voice fixture bound from 5 through 120 seconds.")
        self.tone = b"".join(struct.pack("<h", round(7000 * math.sin(2 * math.pi * 440 * i / 8000)))
                             for i in range(8000))

    async def _event(self, event):
        channel = event.get("channel", {})
        identifier = channel.get("id")
        if event["type"] == "StasisStart" and channel.get("name", "").startswith("PJSIP/"):
            self.records[identifier] = {"channel_id": identifier, "started_utc": stamp(),
                                        "route": event.get("args"), "uplink_samples": 0,
                                        "uplink_nonzero_samples": 0, "digits": [], "tone_bursts": 0}
        record = self.records.get(identifier)
        if record is not None:
            if event["type"] == "ChannelDtmfReceived":
                record["digits"].append({"digit": event["digit"], "received_utc": stamp()})
            if event["type"] == "ChannelDestroyed":
                record.update(destroyed_utc=stamp(), cause=event.get("cause"))
        await super()._event(event)

    async def voice(self, route, caller, link, say):
        if route != "paid-voice":
            raise RuntimeError("Unexpected voice fixture route.")
        call = next(call for call in self.calls.values() if call.link is link)
        media = await call.media
        record = self.records[call.channel_id]
        record["media_ready_utc"] = stamp()
        try:
            async with asyncio.timeout(self.duration):
                while True:
                    await media.play(self.tone)
                    record["tone_bursts"] += 1
        except TimeoutError:
            record["watchdog_utc"] = stamp()
        finally:
            record["handler_ended_utc"] = stamp()


gateway = VoiceGateway()
task = None


@asynccontextmanager
async def lifespan(app):
    global task
    task = asyncio.create_task(gateway.serve())
    try:
        yield
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)


app = FastAPI(lifespan=lifespan)


@app.get("/health")
async def health():
    ready = gateway.connected and task is not None and not task.done()
    return JSONResponse({"ready": ready}, status_code=200 if ready else 503)


@app.get("/state")
async def state():
    return {"observed_utc": stamp(), "gateway": gateway.status(), "calls": list(gateway.records.values()),
            "maximum_voice_seconds": gateway.duration, "tone_hz": 440, "pcm_rate": 8000}


@app.websocket("/internal/media")
async def media(socket: WebSocket):
    await gateway.accept(ObservedSocket(socket, gateway))
