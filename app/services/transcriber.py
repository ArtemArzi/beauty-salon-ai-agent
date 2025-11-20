from openai import AsyncOpenAI
from app.core.config import settings
import structlog
import io

logger = structlog.get_logger()

class TranscriberService:
    def __init__(self):
        self.client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)

    async def transcribe_audio(self, audio_content: bytes) -> str:
        """
        Transcribe audio content using OpenAI Whisper.
        """
        try:
            # OpenAI requires a file-like object with a name
            audio_file = io.BytesIO(audio_content)
            audio_file.name = "voice.ogg" # Telegram usually sends ogg

            transcription = await self.client.audio.transcriptions.create(
                model="whisper-1",
                file=audio_file,
                response_format="text"
            )

            # transcription is a string when response_format="text"
            # or an object if response_format="json" (default)
            # Documentation says response_format="text" returns str.

            logger.info("Transcription complete", length=len(transcription))
            return transcription

        except Exception as e:
            logger.error("Transcription failed", error=str(e))
            return ""

transcriber_service = TranscriberService()
