import asyncio
import json

from starlette.websockets import WebSocketDisconnect as StarletteWebSocketDisconnect
from starlette.websockets import WebSocketState
from websockets.exceptions import ConnectionClosed

from app.services.assistant import voice
from app.services.assistant.router import router


def test_voice_endpoint_is_registered():
    assert any(route.path == "/voice" for route in router.routes)


def test_speech_chunks_split_on_sentence_boundaries():
    chunks = voice._speech_chunks(
        "Stock is low. Salmon is at 12 pounds! Do you want a reorder?"
    )
    assert chunks == [
        "Stock is low.",
        "Salmon is at 12 pounds!",
        "Do you want a reorder?",
    ]


def test_voice_session_transcribes_reasons_and_speaks(monkeypatch):
    class FakeTTS:
        def __init__(self):
            self.messages = []
            self.reads = 0

        async def send(self, message):
            self.messages.append(json.loads(message))

        async def recv(self):
            if self.reads == 0:
                self.reads += 1
                return b"tts-audio"
            raise ConnectionClosed(None, None)

    class FakeDeepgram:
        def __init__(self):
            self.audio = []
            self.emitted_result = False

        async def send(self, audio):
            self.audio.append(audio)

        def __aiter__(self):
            return self

        async def __anext__(self):
            if self.emitted_result:
                raise StopAsyncIteration
            self.emitted_result = True
            return json.dumps({
                "type": "Results",
                "is_final": False,
                "speech_final": True,
                "channel": {"alternatives": [{"transcript": "Check stock"}]},
            })

    class FakeConnect:
        def __init__(self, target):
            self.target = target

        async def __aenter__(self):
            return self.target

        async def __aexit__(self, exc_type, exc, traceback):
            return False

    class FakeWebSocket:
        def __init__(self):
            self.accepted = False
            self.closed = None
            self.outputs = []
            self.done = asyncio.Event()
            self.audio_received = False
            self.client_state = WebSocketState.CONNECTED

        async def accept(self):
            self.accepted = True

        async def close(self, code, reason):
            self.closed = (code, reason)

        async def send_json(self, payload):
            self.outputs.append(payload)
            if payload.get("type") == "turn_complete":
                self.done.set()

        async def send_bytes(self, audio):
            self.outputs.append(audio)

        async def receive(self):
            if not self.audio_received:
                self.audio_received = True
                return {"bytes": self.pending_audio}
            await self.done.wait()
            raise StarletteWebSocketDisconnect(code=1000)

    tts = FakeTTS()
    deepgram = FakeDeepgram()
    websocket = FakeWebSocket()
    sent_audio = object()
    websocket.pending_audio = sent_audio

    async def stream_chat(message, session, app):
        assert message == "Check stock"
        yield 'data: {"delta": "Salmon is available."}\n\n'
        yield 'data: {"done": true, "reply": "Salmon is available."}\n\n'

    monkeypatch.setattr(voice.settings, "deepgram_api_key", "test-key")
    monkeypatch.setattr(voice, "_stt_url", lambda: "wss://stt.test")
    monkeypatch.setattr(voice, "_tts_url", lambda: "wss://tts.test")
    monkeypatch.setattr(voice, "connect", lambda url, **kwargs: FakeConnect(tts if url == "wss://tts.test" else deepgram))
    monkeypatch.setattr(voice.tools, "stream_chat", stream_chat)

    asyncio.run(voice.voice_session(websocket, session=None, app=None))

    output_types = [
        output.get("type") for output in websocket.outputs if isinstance(output, dict)
    ]
    assert sent_audio in deepgram.audio
    assert {"type": "KeepAlive"} in [
        json.loads(message) for message in deepgram.audio if isinstance(message, str)
    ]
    assert {"type": "CloseStream"} in [
        json.loads(message) for message in deepgram.audio if isinstance(message, str)
    ]
    assert b"tts-audio" in websocket.outputs
    assert "transcript" in output_types
    assert "assistant_done" in output_types
    assert "turn_complete" in output_types
    assert tts.messages[-2] == {"type": "Flush"}
    assert tts.messages[-1] == {"type": "Close"}
    assert websocket.closed is None
