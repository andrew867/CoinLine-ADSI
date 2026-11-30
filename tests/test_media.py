import asyncio
import json
import unittest

from coinline_adsi import audio, wire
from coinline_adsi.asterisk import MEDIA_FRAME_BYTES, MEDIA_POSTROLL, MEDIA_PREROLL, Media


class Socket:
    def __init__(self):
        self.events = asyncio.Queue()
        self.sent = []
        self.stop = asyncio.Event()

    async def send_json(self, value):
        self.sent.append(value)
        if value["command"] == "STOP_MEDIA_BUFFERING":
            self.stop.set()

    async def send_bytes(self, value):
        self.sent.append(value)

    async def receive(self):
        return await self.events.get()

    def complete(self, mark):
        self.events.put_nowait({"type": "websocket.receive", "text": json.dumps({
            "event": "MEDIA_BUFFERING_COMPLETED", "correlation_id": mark})})


class MediaTests(unittest.IsolatedAsyncioTestCase):
    async def test_playback_padding_and_complete_silent_postroll(self):
        self.assertEqual(len(MEDIA_PREROLL), 5 * 320)
        self.assertEqual(MEDIA_POSTROLL, bytes(320))
        for pcm in (bytes([1, 2]) * 160, audio.cas(), audio.bell202(wire.CONNECT), audio.bell202(wire.LAB)):
            with self.subTest(samples=len(pcm) // 2):
                socket = Socket()
                media = Media(socket)
                receiver = asyncio.create_task(media.receive())
                playback = asyncio.create_task(media.play(pcm))
                try:
                    await asyncio.wait_for(socket.stop.wait(), 1)
                    self.assertEqual(socket.sent[0], {"command": "START_MEDIA_BUFFERING"})
                    self.assertEqual(socket.sent[-1]["command"], "STOP_MEDIA_BUFFERING")
                    chunks = socket.sent[1:-1]
                    self.assertTrue(all(0 < len(chunk) <= 6400 and len(chunk) % MEDIA_FRAME_BYTES == 0 for chunk in chunks))
                    actual = b"".join(chunks)
                    expected = bytes(1600) + pcm + bytes(-len(pcm) % 320) + bytes(320)
                    self.assertEqual(actual, expected)
                    self.assertFalse(playback.done())
                    socket.complete("unrelated")
                    await asyncio.sleep(0)
                    self.assertFalse(playback.done())
                    before = asyncio.get_running_loop().time()
                    socket.complete(socket.sent[-1]["correlation_id"])
                    self.assertGreaterEqual(await asyncio.wait_for(playback, 1), before)
                    self.assertIsNone(media.mark)
                finally:
                    socket.events.put_nowait({"type": "websocket.disconnect"})
                    await receiver
                    if not playback.done():
                        playback.cancel()
