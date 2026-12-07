import os

import httpx
import pytest

from app.core.config import settings


pytestmark = pytest.mark.skipif(
    os.getenv("RUN_DEEPGRAM_LIVE_TESTS") != "1" or not settings.deepgram_api_key,
    reason="Set RUN_DEEPGRAM_LIVE_TESTS=1 and DEEPGRAM_API_KEY to run the production test",
)


def test_live_deepgram_tts_then_stt():
    phrase = "ChefVision salmon stock is low."
    headers = {"Authorization": f"Token {settings.deepgram_api_key}"}

    with httpx.Client(timeout=30) as client:
        tts_response = client.post(
            "https://api.deepgram.com/v2/speak",
            headers={**headers, "Content-Type": "application/json"},
            params={
                "model": settings.deepgram_tts_model,
                "encoding": "linear16",
                "sample_rate": settings.voice_output_sample_rate,
                "container": "wav",
            },
            json={"text": phrase},
        )
        assert tts_response.status_code == 200, tts_response.text
        audio = tts_response.content
        assert audio

        stt_response = client.post(
            "https://api.deepgram.com/v1/listen",
            headers={
                **headers,
                "Content-Type": tts_response.headers.get(
                    "content-type", "audio/wav"
                ),
            },
            params={
                "model": settings.deepgram_stt_model,
                "language": settings.deepgram_stt_language,
                "smart_format": "true",
                "punctuate": "true",
            },
            content=audio,
        )

    assert stt_response.status_code == 200, stt_response.text
    payload = stt_response.json()
    transcript = (
        payload.get("results", {})
        .get("channels", [{}])[0]
        .get("alternatives", [{}])[0]
        .get("transcript", "")
        .lower()
    )
    assert "salmon" in transcript
    assert "low" in transcript
