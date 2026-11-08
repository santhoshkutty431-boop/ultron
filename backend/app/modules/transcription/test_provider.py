from pathlib import Path
from typing import Optional
from backend.app.modules.transcription.base import BaseTranscriptionProvider
from backend.app.modules.transcription.schemas import (
    TranscriptResult,
    TranscriptSegmentSchema,
    TranscriptWordSchema,
)


class TestTranscriptionProvider(BaseTranscriptionProvider):
    """
    Deterministic test transcription provider strictly isolated for testing.
    Produces accurate timestamps and word-level segmentation for Tamil, English, and Tanglish.
    """

    @property
    def name(self) -> str:
        return "TestTranscriptionProvider"

    def is_configured(self) -> bool:
        return True

    def transcribe(
        self,
        audio_path: Path,
        language: Optional[str] = None,
        prompt: Optional[str] = None
    ) -> TranscriptResult:
        target = Path(audio_path).resolve()
        if not target.is_file():
            raise FileNotFoundError(f"Audio file not found: {target}")

        filename = target.name.lower()

        # Deterministic scenario selection based on filename or language parameter
        if "tamil" in filename or language == "ta":
            return self._build_tamil_transcript()
        elif "tanglish" in filename or language == "ta-en":
            return self._build_tanglish_transcript()
        else:
            return self._build_english_transcript()

    def _build_tamil_transcript(self) -> TranscriptResult:
        full_text = "வணக்கம் நண்பர்களே! இந்த வீடியோவில் நாம் ஒரு புதிய AI தொழில்நுட்பம் பற்றி பார்க்கப் போகிறோம். இது உங்கள் படைப்பாற்றலை அடுத்த நிலைக்கு கொண்டு செல்லும். மறக்காமல் சப்ஸ்கிரைப் செய்யுங்கள்!"
        segments = [
            TranscriptSegmentSchema(
                segment_index=0,
                start_time=0.0,
                end_time=3.5,
                text="வணக்கம் நண்பர்களே! இந்த வீடியோவில் நாம் ஒரு புதிய AI தொழில்நுட்பம் பற்றி பார்க்கப் போகிறோம்.",
                language="ta",
                confidence=0.98,
                speaker_id="speaker_1",
                words=[
                    TranscriptWordSchema(word="வணக்கம்", start_time=0.0, end_time=0.6, confidence=0.99),
                    TranscriptWordSchema(word="நண்பர்களே!", start_time=0.7, end_time=1.2, confidence=0.98),
                    TranscriptWordSchema(word="இந்த", start_time=1.3, end_time=1.5, confidence=0.99),
                    TranscriptWordSchema(word="வீடியோவில்", start_time=1.6, end_time=2.1, confidence=0.97),
                    TranscriptWordSchema(word="நாம்", start_time=2.2, end_time=2.4, confidence=0.99),
                    TranscriptWordSchema(word="ஒரு", start_time=2.4, end_time=2.6, confidence=0.99),
                    TranscriptWordSchema(word="புதிய", start_time=2.6, end_time=2.9, confidence=0.98),
                    TranscriptWordSchema(word="AI", start_time=2.9, end_time=3.1, confidence=0.99),
                    TranscriptWordSchema(word="தொழில்நுட்பம்", start_time=3.1, end_time=3.3, confidence=0.96),
                    TranscriptWordSchema(word="பார்க்கப்", start_time=3.3, end_time=3.4, confidence=0.97),
                    TranscriptWordSchema(word="போகிறோம்.", start_time=3.4, end_time=3.5, confidence=0.98),
                ]
            ),
            TranscriptSegmentSchema(
                segment_index=1,
                start_time=3.6,
                end_time=6.8,
                text="இது உங்கள் படைப்பாற்றலை அடுத்த நிலைக்கு கொண்டு செல்லும். மறக்காமல் சப்ஸ்கிரைப் செய்யுங்கள்!",
                language="ta",
                confidence=0.97,
                speaker_id="speaker_1",
                words=[
                    TranscriptWordSchema(word="இது", start_time=3.6, end_time=3.8, confidence=0.99),
                    TranscriptWordSchema(word="உங்கள்", start_time=3.8, end_time=4.1, confidence=0.98),
                    TranscriptWordSchema(word="படைப்பாற்றலை", start_time=4.2, end_time=4.9, confidence=0.97),
                    TranscriptWordSchema(word="அடுத்த", start_time=5.0, end_time=5.3, confidence=0.99),
                    TranscriptWordSchema(word="நிலைக்கு", start_time=5.3, end_time=5.7, confidence=0.98),
                    TranscriptWordSchema(word="கொண்டு", start_time=5.8, end_time=6.1, confidence=0.99),
                    TranscriptWordSchema(word="செல்லும்.", start_time=6.1, end_time=6.4, confidence=0.98),
                    TranscriptWordSchema(word="சப்ஸ்கிரைப்", start_time=6.4, end_time=6.8, confidence=0.97),
                ]
            )
        ]
        return TranscriptResult(
            language="ta",
            detected_language="ta",
            duration_seconds=6.8,
            full_text=full_text,
            segments=segments,
            provider_name=self.name,
            model_id="deterministic-test"
        )

    def _build_tanglish_transcript(self) -> TranscriptResult:
        full_text = "Hey guys! Innaiku video-la oru super AI tool pathi solren. Romba easy-ah video create pannalam, kandippa miss pannadheenga!"
        segments = [
            TranscriptSegmentSchema(
                segment_index=0,
                start_time=0.0,
                end_time=3.2,
                text="Hey guys! Innaiku video-la oru super AI tool pathi solren.",
                language="ta-en",
                confidence=0.98,
                speaker_id="speaker_1",
                words=[
                    TranscriptWordSchema(word="Hey", start_time=0.0, end_time=0.4, confidence=0.99),
                    TranscriptWordSchema(word="guys!", start_time=0.4, end_time=0.8, confidence=0.99),
                    TranscriptWordSchema(word="Innaiku", start_time=0.9, end_time=1.4, confidence=0.97),
                    TranscriptWordSchema(word="video-la", start_time=1.5, end_time=1.9, confidence=0.98),
                    TranscriptWordSchema(word="oru", start_time=2.0, end_time=2.2, confidence=0.99),
                    TranscriptWordSchema(word="super", start_time=2.2, end_time=2.5, confidence=0.99),
                    TranscriptWordSchema(word="AI", start_time=2.5, end_time=2.7, confidence=0.99),
                    TranscriptWordSchema(word="tool", start_time=2.7, end_time=2.9, confidence=0.99),
                    TranscriptWordSchema(word="pathi", start_time=2.9, end_time=3.1, confidence=0.97),
                    TranscriptWordSchema(word="solren.", start_time=3.1, end_time=3.2, confidence=0.98),
                ]
            ),
            TranscriptSegmentSchema(
                segment_index=1,
                start_time=3.3,
                end_time=6.5,
                text="Romba easy-ah video create pannalam, kandippa miss pannadheenga!",
                language="ta-en",
                confidence=0.97,
                speaker_id="speaker_1",
                words=[
                    TranscriptWordSchema(word="Romba", start_time=3.3, end_time=3.7, confidence=0.98),
                    TranscriptWordSchema(word="easy-ah", start_time=3.7, end_time=4.1, confidence=0.97),
                    TranscriptWordSchema(word="video", start_time=4.2, end_time=4.5, confidence=0.99),
                    TranscriptWordSchema(word="create", start_time=4.6, end_time=4.9, confidence=0.99),
                    TranscriptWordSchema(word="pannalam,", start_time=4.9, end_time=5.3, confidence=0.98),
                    TranscriptWordSchema(word="kandippa", start_time=5.4, end_time=5.8, confidence=0.99),
                    TranscriptWordSchema(word="miss", start_time=5.9, end_time=6.1, confidence=0.99),
                    TranscriptWordSchema(word="pannadheenga!", start_time=6.1, end_time=6.5, confidence=0.97),
                ]
            )
        ]
        return TranscriptResult(
            language="ta-en",
            detected_language="ta-en",
            duration_seconds=6.5,
            full_text=full_text,
            segments=segments,
            provider_name=self.name,
            model_id="deterministic-test"
        )

    def _build_english_transcript(self) -> TranscriptResult:
        full_text = "Welcome to Creator OS. In this session, we will explore the automated short-form video generation engine. Stay tuned until the very end."
        segments = [
            TranscriptSegmentSchema(
                segment_index=0,
                start_time=0.0,
                end_time=3.0,
                text="Welcome to Creator OS. In this session, we will explore the automated short-form video generation engine.",
                language="en",
                confidence=0.99,
                speaker_id="speaker_1",
                words=[
                    TranscriptWordSchema(word="Welcome", start_time=0.0, end_time=0.5, confidence=0.99),
                    TranscriptWordSchema(word="to", start_time=0.5, end_time=0.7, confidence=0.99),
                    TranscriptWordSchema(word="Creator", start_time=0.7, end_time=1.1, confidence=0.99),
                    TranscriptWordSchema(word="OS.", start_time=1.1, end_time=1.4, confidence=0.99),
                    TranscriptWordSchema(word="In", start_time=1.5, end_time=1.6, confidence=0.99),
                    TranscriptWordSchema(word="this", start_time=1.6, end_time=1.8, confidence=0.99),
                    TranscriptWordSchema(word="session,", start_time=1.8, end_time=2.2, confidence=0.99),
                    TranscriptWordSchema(word="we", start_time=2.2, end_time=2.4, confidence=0.99),
                    TranscriptWordSchema(word="will", start_time=2.4, end_time=2.6, confidence=0.99),
                    TranscriptWordSchema(word="explore", start_time=2.6, end_time=3.0, confidence=0.99),
                ]
            ),
            TranscriptSegmentSchema(
                segment_index=1,
                start_time=3.1,
                end_time=5.8,
                text="Stay tuned until the very end.",
                language="en",
                confidence=0.99,
                speaker_id="speaker_1",
                words=[
                    TranscriptWordSchema(word="Stay", start_time=3.1, end_time=3.4, confidence=0.99),
                    TranscriptWordSchema(word="tuned", start_time=3.4, end_time=3.8, confidence=0.99),
                    TranscriptWordSchema(word="until", start_time=3.9, end_time=4.3, confidence=0.99),
                    TranscriptWordSchema(word="the", start_time=4.3, end_time=4.5, confidence=0.99),
                    TranscriptWordSchema(word="very", start_time=4.5, end_time=4.9, confidence=0.99),
                    TranscriptWordSchema(word="end.", start_time=4.9, end_time=5.4, confidence=0.99),
                ]
            )
        ]
        return TranscriptResult(
            language="en",
            detected_language="en",
            duration_seconds=5.8,
            full_text=full_text,
            segments=segments,
            provider_name=self.name,
            model_id="deterministic-test"
        )
