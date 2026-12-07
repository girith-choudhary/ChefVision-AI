import asyncio
import json
import logging
import re
from urllib.parse import urlencode

from fastapi import WebSocket, WebSocketDisconnect
from sqlalchemy.ext.asyncio import AsyncSession
from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosed

from app.core.config import settings
from app.services.assistant import tools

logger = logging.getLogger("uvicorn.error")


def _headers() -> dict[str, str]:
    return {"Authorization": f"Token {settings.deepgram_api_key}"}


def _stt_url() -> str:
    query = urlencode(
        {
            "model": settings.deepgram_stt_model,
            "language": settings.deepgram_stt_language,
            "encoding": "linear16",
            "sample_rate": settings.voice_input_sample_rate,
            "channels": 1,
            "interim_results": "true",
            "punctuate": "true",
            "smart_format": "true",
            "vad_events": "true",
            "utterance_end_ms": 1_000,
            "endpointing": 700,
        }
    )
    return f"wss://api.deepgram.com/v1/listen?{query}"


def _tts_url() -> str:
    query = urlencode(
        {
            "model": settings.deepgram_tts_model,
            "encoding": "linear16",
            "sample_rate": settings.voice_output_sample_rate,
        }
    )
    return f"wss://api.deepgram.com/v2/speak?{query}"


def _transcript(payload: dict) -> str:
    alternatives = payload.get("channel", {}).get("alternatives") or []
    return str(alternatives[0].get("transcript", "")).strip() if alternatives else ""


def _speech_chunks(text: str, *, max_length: int = 240) -> list[str]:
    normalized = re.sub(r"[#*_`>|]", " ", text)
    normalized = re.sub(r"\s+", " ", normalized).strip()
    if not normalized:
        return []

    chunks: list[str] = []
    remaining = normalized
    while remaining:
        boundary = re.search(r"[.!?](?:\s|$)", remaining)
        if boundary and boundary.start() < max_length:
            end = boundary.end()
        elif len(remaining) <= max_length:
            end = len(remaining)
        else:
            space = remaining.rfind(" ", 0, max_length)
            comma = remaining.rfind(",", 0, max_length)
            end = max(space, comma) + 1 if max(space, comma) > 0 else max_length

        chunk = remaining[:end].strip()
        if chunk:
            chunks.append(chunk)
        remaining = remaining[end:].lstrip()
    return chunks


async def _safe_send_json(websocket: WebSocket, payload: dict) -> None:
    if websocket.client_state.name == "CONNECTED":
        await websocket.send_json(payload)


async def _safe_send_bytes(websocket: WebSocket, audio: bytes) -> None:
    if websocket.client_state.name == "CONNECTED":
        await websocket.send_bytes(audio)


async def _keep_stt_alive(deepgram) -> None:
    try:
        while True:
            await deepgram.send(json.dumps({"type": "KeepAlive"}))
            await asyncio.sleep(5)
    except ConnectionClosed:
        pass


async def _speak(websocket: WebSocket, text: str) -> None:
    chunks = _speech_chunks(text)
    if not chunks:
        return

    async with connect(_tts_url(), additional_headers=_headers(), max_size=None) as tts:
        async def send_text() -> None:
            for chunk in chunks:
                await tts.send(json.dumps({"type": "Speak", "text": chunk}))
            await tts.send(json.dumps({"type": "Flush"}))
            await tts.send(json.dumps({"type": "Close"}))

        producer = asyncio.create_task(send_text())
        try:
            while True:
                try:
                    message = await asyncio.wait_for(tts.recv(), timeout=20)
                except TimeoutError as exc:
                    raise RuntimeError("Deepgram TTS timed out") from exc
                if isinstance(message, bytes):
                    await _safe_send_bytes(websocket, message)
                else:
                    payload = json.loads(message)
                    if payload.get("type") == "Error":
                        raise RuntimeError(payload.get("description") or "Deepgram TTS failed")
        except ConnectionClosed:
            pass
        finally:
            await producer


async def _assistant_turn(
    websocket: WebSocket,
    message: str,
    *,
    session: AsyncSession,
    app,
) -> str:
    reply = "Empty response."
    await _safe_send_json(websocket, {"type": "state", "state": "thinking"})

    async for raw_sse in tools.stream_chat(message, session, app=app):
        if not raw_sse.startswith("data: "):
            continue
        raw = raw_sse[6:].strip()
        if raw == "[DONE]":
            continue
        try:
            payload = json.loads(raw)
        except ValueError:
            continue

        if "delta" in payload:
            await _safe_send_json(
                websocket,
                {"type": "assistant_delta", "delta": payload["delta"]},
            )
        elif "step" in payload:
            await _safe_send_json(websocket, {"type": "assistant_step", "step": payload["step"]})
        elif "tool_call" in payload:
            await _safe_send_json(websocket, {"type": "tool_call", "tool_call": payload["tool_call"]})
        elif "tool_result" in payload:
            await _safe_send_json(
                websocket,
                {"type": "tool_result", "tool_result": payload["tool_result"]},
            )
        elif "error" in payload:
            raise RuntimeError(str(payload["error"]))
        elif payload.get("done"):
            reply = payload.get("reply") or reply

    await _safe_send_json(
        websocket,
        {
            "type": "assistant_done",
            "reply": reply,
            "trace_id": None,
        },
    )
    return reply


async def _receive_deepgram(
    websocket: WebSocket,
    deepgram,
    *,
    session: AsyncSession,
    app,
    audio_gate: asyncio.Event,
    stop_requested: asyncio.Event,
    stop_turn_finished: asyncio.Event,
    turn_started: asyncio.Event,
) -> None:
    state = "listening"
    pending_transcript = ""

    async def finish_turn(transcript: str) -> None:
        nonlocal state
        if state != "listening" or not transcript:
            return

        state = "thinking"
        logger.info("Voice assistant turn started: %r", transcript)
        turn_started.set()
        try:
            audio_gate.clear()
            reply = await _assistant_turn(websocket, transcript, session=session, app=app)
            await _speak(websocket, reply)
            await _safe_send_json(websocket, {"type": "turn_complete", "reply": reply})
            logger.info("Voice assistant turn completed")
        except Exception as exc:
            logger.exception("Assistant voice turn failed")
            await _safe_send_json(websocket, {"type": "error", "message": str(exc)})
        finally:
            state = "listening"
            audio_gate.set()
            await _safe_send_json(websocket, {"type": "state", "state": "listening"})
            if stop_requested.is_set():
                stop_turn_finished.set()

    async for message in deepgram:
        if not isinstance(message, str):
            continue
        try:
            payload = json.loads(message)
        except ValueError:
            continue

        message_type = payload.get("type")
        if message_type == "Results":
            transcript = _transcript(payload)
            is_final = bool(payload.get("is_final"))
            speech_final = bool(payload.get("speech_final"))

            if transcript:
                await _safe_send_json(
                    websocket,
                    {"type": "transcript", "text": transcript, "is_final": is_final},
                )

            if is_final:
                pending_transcript = transcript
            if speech_final:
                final_transcript = transcript or pending_transcript
                pending_transcript = ""
                await finish_turn(final_transcript)
        elif message_type == "UtteranceEnd" and pending_transcript:
            final_transcript = pending_transcript
            pending_transcript = ""
            await finish_turn(final_transcript)
        elif message_type == "Error":
            raise RuntimeError(payload.get("description") or "Deepgram STT failed")


async def voice_session(websocket: WebSocket, session: AsyncSession, app) -> None:
    if not settings.deepgram_api_key:
        await websocket.accept()
        await websocket.close(code=1008, reason="Deepgram API key is not configured")
        return

    await websocket.accept()
    await _safe_send_json(
        websocket,
        {
            "type": "ready",
            "input_sample_rate": settings.voice_input_sample_rate,
            "output_sample_rate": settings.voice_output_sample_rate,
            "stt_model": settings.deepgram_stt_model,
            "tts_model": settings.deepgram_tts_model,
        },
    )

    async with connect(_stt_url(), additional_headers=_headers(), max_size=None) as deepgram:
        audio_frames = 0
        audio_gate = asyncio.Event()
        audio_gate.set()
        stop_requested = asyncio.Event()
        stop_turn_finished = asyncio.Event()
        turn_started = asyncio.Event()
        keepalive = asyncio.create_task(_keep_stt_alive(deepgram))
        receiver = asyncio.create_task(
            _receive_deepgram(
                websocket,
                deepgram,
                session=session,
                app=app,
                audio_gate=audio_gate,
                stop_requested=stop_requested,
                stop_turn_finished=stop_turn_finished,
                turn_started=turn_started,
            )
        )
        try:
            while True:
                incoming = await websocket.receive()
                if incoming.get("type") == "websocket.disconnect":
                    break
                audio = incoming.get("bytes")
                if audio is None:
                    control = incoming.get("text")
                    if not control:
                        continue
                    try:
                        control_payload = json.loads(control)
                    except ValueError:
                        continue
                    if control_payload.get("type") == "stop":
                        stop_requested.set()
                        stop_turn_finished.clear()
                        await deepgram.send(json.dumps({"type": "Finalize"}))
                        try:
                            await asyncio.wait_for(stop_turn_finished.wait(), timeout=3)
                        except TimeoutError:
                            if turn_started.is_set():
                                try:
                                    await asyncio.wait_for(stop_turn_finished.wait(), timeout=60)
                                except TimeoutError:
                                    logger.warning("Voice assistant turn did not finish before stop timeout")
                            else:
                                logger.info("Voice stop timed out before a final turn completed")
                        break
                    continue
                if audio_gate.is_set():
                    audio_frames += 1
                    if audio_frames == 1:
                        logger.info("Voice audio stream started")
                    await deepgram.send(audio)
        except WebSocketDisconnect:
            pass
        except Exception as exc:
            logger.exception("Assistant voice websocket failed")
            await _safe_send_json(websocket, {"type": "error", "message": str(exc)})
        finally:
            logger.info("Voice websocket closed after %d audio frames", audio_frames)
            keepalive.cancel()
            receiver.cancel()
            try:
                await receiver
            except (asyncio.CancelledError, ConnectionClosed, RuntimeError):
                pass
            try:
                await deepgram.send(json.dumps({"type": "CloseStream"}))
            except ConnectionClosed:
                pass
