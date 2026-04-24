"""
AutoVidAI - ADVANCED Voice Engine
Supports: Google Cloud TTS (1M free) + Edge TTS (unlimited free) + ElevenLabs
"""

import os
import asyncio
from pathlib import Path
from typing import Optional, Dict
from loguru import logger

TEMP_DIR = Path("temp")
TEMP_DIR.mkdir(exist_ok=True)

AVAILABLE_VOICES = {
    "V001": {"name": "Marcus", "gender": "Male", "accent": "American", "style": "Authoritative"},
    "V002": {"name": "James", "gender": "Male", "accent": "British", "style": "Professional"},
    "V003": {"name": "Sarah", "gender": "Female", "accent": "American", "style": "Warm"},
    "V004": {"name": "Emma", "gender": "Female", "accent": "British", "style": "Clear"},
    "V005": {"name": "David", "gender": "Male", "accent": "American", "style": "Energetic"},
    "V006": {"name": "Aria", "gender": "Female", "accent": "American", "style": "Soothing"},
}

# Google Cloud TTS voice mapping
GOOGLE_VOICES = {
    "V001": {"name": "en-US-Studio-M", "gender": "MALE"},
    "V002": {"name": "en-GB-Studio-B", "gender": "MALE"},
    "V003": {"name": "en-US-Studio-O", "gender": "FEMALE"},
    "V004": {"name": "en-GB-Studio-C", "gender": "FEMALE"},
    "V005": {"name": "en-US-Studio-M", "gender": "MALE"},
    "V006": {"name": "en-US-Studio-O", "gender": "FEMALE"},
}

# Edge TTS mapping (free, always available)
EDGE_VOICES = {
    "V001": "en-US-GuyNeural",
    "V002": "en-GB-RyanNeural",
    "V003": "en-US-JennyNeural",
    "V004": "en-GB-SoniaNeural",
    "V005": "en-US-EricNeural",
    "V006": "en-US-AriaNeural",
}


class VoiceEngine:
    """Multi-provider voice engine with auto-fallback."""

    def __init__(
        self,
        google_api_key: Optional[str] = None,
        elevenlabs_api_key: Optional[str] = None
    ) -> None:
        self.google_key = google_api_key
        self.elevenlabs_key = elevenlabs_api_key
        
        # Priority: Google > ElevenLabs > Edge
        self.engines = []
        if self.google_key:
            self.engines.append("google")
            logger.info("Google Cloud TTS: READY (1M free chars/month)")
        if self.elevenlabs_key:
            self.engines.append("elevenlabs")
            logger.info("ElevenLabs: READY")
        self.engines.append("edge")
        logger.info("Edge TTS: READY (unlimited free, fallback)")

    def text_to_speech(
        self,
        text: str,
        voice_id: str = "V001",
        output_path: Optional[str] = None,
        speed: float = 1.0,
        progress_callback=None
    ) -> Optional[str]:
        """Convert text to speech using best available engine."""
        if not text or not text.strip():
            logger.error("No text provided")
            return None

        if not output_path:
            output_path = str(TEMP_DIR / f"voice_{hash(text) % 10000}.mp3")

        # Try each engine in order
        for engine in self.engines:
            try:
                if progress_callback:
                    progress_callback(f"Generating voice with {engine}...")

                if engine == "google":
                    result = self._google_tts(text, voice_id, output_path, speed)
                elif engine == "elevenlabs":
                    result = self._elevenlabs_tts(text, voice_id, output_path, speed)
                elif engine == "edge":
                    result = self._edge_tts(text, voice_id, output_path, speed)
                else:
                    continue

                if result and os.path.exists(result) and os.path.getsize(result) > 1000:
                    logger.info(f"Voice generated with {engine}: {result}")
                    return result

            except Exception as e:
                logger.warning(f"{engine} failed: {e}, trying next...")
                continue

        logger.error("All voice engines failed")
        return None

    def _google_tts(self, text: str, voice_id: str, output_path: str, speed: float) -> Optional[str]:
        """Google Cloud TTS - 1M free chars/month."""
        try:
            import requests
            
            voice_config = GOOGLE_VOICES.get(voice_id, GOOGLE_VOICES["V001"])
            
            url = f"https://texttospeech.googleapis.com/v1/text:synthesize?key={self.google_key}"
            
            data = {
                "input": {"text": text[:5000]},
                "voice": {
                    "languageCode": "en-US",
                    "name": voice_config["name"],
                    "ssmlGender": voice_config["gender"]
                },
                "audioConfig": {
                    "audioEncoding": "MP3",
                    "speakingRate": speed,
                    "pitch": 0.0,
                    "volumeGainDb": 0.0
                }
            }
            
            response = requests.post(url, json=data, timeout=30)
            
            if response.status_code == 200:
                result = response.json()
                audio_content = result.get("audioContent")
                
                if audio_content:
                    import base64
                    audio_bytes = base64.b64decode(audio_content)
                    with open(output_path, "wb") as f:
                        f.write(audio_bytes)
                    logger.info(f"Google TTS saved: {output_path}")
                    return output_path
            else:
                logger.warning(f"Google TTS error: {response.status_code} {response.text[:100]}")
                return None

        except Exception as e:
            logger.error(f"Google TTS failed: {e}")
            return None

    def _elevenlabs_tts(self, text: str, voice_id: str, output_path: str, speed: float) -> Optional[str]:
        """ElevenLabs TTS - premium quality."""
        try:
            import requests
            
            voice_info = AVAILABLE_VOICES.get(voice_id, AVAILABLE_VOICES["V001"])
            
            url = f"https://api.elevenlabs.io/v1/text-to-speech/pNInz6obpgDQGcFmaJgB"
            
            headers = {
                "Accept": "audio/mpeg",
                "Content-Type": "application/json",
                "xi-api-key": self.elevenlabs_key
            }
            
            data = {
                "text": text[:5000],
                "model_id": "eleven_monolingual_v1",
                "voice_settings": {
                    "stability": 0.5,
                    "similarity_boost": 0.75,
                    "speed": speed
                }
            }
            
            response = requests.post(url, json=data, headers=headers, timeout=60)
            
            if response.status_code == 200:
                with open(output_path, "wb") as f:
                    f.write(response.content)
                logger.info(f"ElevenLabs saved: {output_path}")
                return output_path
            else:
                logger.warning(f"ElevenLabs error: {response.status_code}")
                return None

        except Exception as e:
            logger.error(f"ElevenLabs failed: {e}")
            return None

    def _edge_tts(self, text: str, voice_id: str, output_path: str, speed: float) -> Optional[str]:
        """Microsoft Edge TTS - free, unlimited, always available."""
        try:
            import edge_tts
            
            edge_voice = EDGE_VOICES.get(voice_id, "en-US-GuyNeural")
            speed_str = "+0%" if speed == 1.0 else f"+{int((speed - 1) * 100)}%"
            
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            
            try:
                communicate = edge_tts.Communicate(text=text, voice=edge_voice, rate=speed_str)
                loop.run_until_complete(communicate.save(output_path))
            finally:
                loop.close()
            
            if os.path.exists(output_path) and os.path.getsize(output_path) > 1000:
                logger.info(f"Edge TTS saved: {output_path}")
                return output_path
            return None

        except Exception as e:
            logger.error(f"Edge TTS failed: {e}")
            return None

    def preview_voice(self, voice_id: str = "V001") -> Optional[str]:
        """Generate a short voice preview."""
        preview_text = "Hello! This is a preview of how this voice sounds. It should be clear and natural."
        preview_path = str(TEMP_DIR / f"preview_{voice_id}.mp3")
        return self.text_to_speech(preview_text, voice_id, preview_path)

    def get_audio_duration(self, audio_path: str) -> float:
        """Get audio duration in seconds."""
        try:
            import subprocess
            cmd = ["ffprobe", "-v", "error", "-show_entries", "format=duration",
                   "-of", "default=noprint_wrappers=1:nokey=1", audio_path]
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
            return float(result.stdout.strip())
        except Exception:
            return 0.0