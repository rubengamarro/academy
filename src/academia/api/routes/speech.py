"""Voice for the browser: speech -> text and text -> speech."""

from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field

from academia.api.voice_service import VoiceService, VoiceUnavailableError
from academia.languages import get_language

router = APIRouter(prefix="/api/speech", tags=["speech"])

NO_VOICE = 'La voz no está instalada en el servidor: pip install -e ".[voice]"'


class SynthesizeIn(BaseModel):
    language: str
    text: str = Field(min_length=1, max_length=2000)
    slow: bool = False


def _voice(request: Request) -> VoiceService:
    return request.app.state.voice


@router.post("/transcribe")
def transcribe(
    request: Request,
    audio: Annotated[UploadFile, File()],
    language: Annotated[str, Form()],
) -> dict[str, str]:
    """Turn the recording from the browser's microphone into text (Whisper)."""
    try:
        text = _voice(request).transcribe(audio.file, get_language(language))
    except VoiceUnavailableError:
        raise HTTPException(503, NO_VOICE) from None
    return {"text": text}


@router.post("/synthesize")
def synthesize(data: SynthesizeIn, request: Request) -> Response:
    """Read a text aloud (Piper) and return a WAV file for the browser to play."""
    try:
        wav = _voice(request).synthesize(data.text, get_language(data.language), data.slow)
    except VoiceUnavailableError:
        raise HTTPException(503, NO_VOICE) from None
    return Response(content=wav, media_type="audio/wav")
