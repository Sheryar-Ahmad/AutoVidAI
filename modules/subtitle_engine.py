"""
AutoVidAI Subtitle Engine Module

STEP 12: Secure, reliable subtitle generation and burning.
- Generates subtitles via Whisper tiny (OpenAI via third-party).
- Formats .srt files.
- Burns subtitles into video using ffmpeg-python.

All major functions are error-handled and loguru-logged.
"""

import os
import hashlib
from typing import List, Tuple, Optional
from loguru import logger
import openai
import ffmpeg

CACHE_DIR = "temp"
WHISPER_MODEL = "whisper-1"  # For OpenAI API compatibility, may be 'tiny' for some wrappers
DEFAULT_LANGUAGE = "en"

def safe_path(path: str) -> str:
    """
    Sanitizes file paths to prevent directory traversal attacks.

    Args:
        path: Input path

    Returns:
        Sanitized absolute file path
    """
    try:
        base_dir = os.path.abspath(os.getcwd())
        abs_path = os.path.abspath(path)
        if not abs_path.startswith(base_dir):
            raise ValueError("Unsafe file path detected.")
        return abs_path
    except Exception as e:
        logger.error(f"SubtitleEngine: Path sanitization failed: {e}")
        raise

def whisper_cache_key(audio_path: str, language: str) -> str:
    """
    Generates a cache key for the audio-language pair.

    Args:
        audio_path: Audio file path
        language: Language code

    Returns:
        Cache key as hex string
    """
    h = hashlib.sha256()
    try:
        h.update(os.path.abspath(audio_path).encode())
        h.update(language.encode())
    except Exception:
        pass
    return h.hexdigest()

def generate_subtitles(audio_path: str, language: str = DEFAULT_LANGUAGE) -> List[Tuple[float, float, str]]:
    """
    Use Whisper 'tiny' model to generate subtitles as [(start, end, text), ...].
    Caches results by audio+lang hash.

    Args:
        audio_path: Path to audio file (MP3)
        language: Subtitle language (default 'en')

    Returns:
        List of (start_time, end_time, text)
    """
    try:
        safe_audio = safe_path(audio_path)
        cache_key = whisper_cache_key(safe_audio, language)
        srt_cache = os.path.join(CACHE_DIR, f"{cache_key}.srt")
        # If cached SRT exists, read and parse to tuples
        if os.path.isfile(srt_cache):
            logger.info(f"SubtitleEngine: Using cached subtitles for {audio_path}")
            with open(srt_cache, "r", encoding="utf-8") as f:
                return parse_srt(f.read())
        # Whisper API: Attempt transcription
        logger.info(f"SubtitleEngine: Generating subtitles for {audio_path}")
        # --- Secure OpenAI setup: do NOT put API keys here, must be in .env
        openai.api_key = os.getenv("OPENAI_API_KEY")
        if not openai.api_key:
            logger.warning("SubtitleEngine: OpenAI API Key not found in environment, subtitles skipped!")
            return []
        with open(safe_audio, "rb") as audio_file:
            transcript = openai.audio.transcriptions.create(
                model=WHISPER_MODEL,
                file=audio_file,
                language=language,
                response_format="srt"
            )
            srt_text = transcript
        with open(srt_cache, "w", encoding="utf-8") as f:
            f.write(srt_text)
        logger.info("SubtitleEngine: Subtitles generated and cached.")
        return parse_srt(srt_text)
    except Exception as e:
        logger.warning(f"SubtitleEngine: Subtitle generation failed: {e}")
        return []

def create_srt_file(subtitles: List[Tuple[float, float, str]], output_path: str) -> str:
    """
    Create SRT file from [(start, end, text), ...].

    Args:
        subtitles: List of (start, end, text)
        output_path: Path to save .srt file

    Returns:
        Output SRT file path
    """
    try:
        safe_out = safe_path(output_path)
        with open(safe_out, "w", encoding="utf-8") as f:
            for idx, (start, end, text) in enumerate(subtitles, 1):
                f.write(f"{idx}\n")
                f.write(f"{format_srt_time(start)} --> {format_srt_time(end)}\n")
                f.write(f"{text.strip()}\n\n")
        logger.info(f"SubtitleEngine: SRT file saved: {output_path}")
        return safe_out
    except Exception as e:
        logger.error(f"SubtitleEngine: SRT creation failed: {e}")
        return ""

def burn_subtitles(video_path: str, srt_path: str, output_path: str) -> Optional[str]:
    """
    Burn subtitles (.srt) into video using ffmpeg.

    Args:
        video_path: Input video file
        srt_path: SRT subtitle file
        output_path: Result video path

    Returns:
        Output video path or None
    """
    try:
        safe_video = safe_path(video_path)
        safe_srt = safe_path(srt_path)
        safe_out = safe_path(output_path)
        # ASS filter for hardcoded style (ffmpeg must be present)
        # Style: Arial Bold, 52px, white, black outline, shadow
        vf = (
            f"subtitles='{safe_srt}':force_style="
            "'FontName=Arial,"
            "FontSize=52,"
            "PrimaryColour=&HFFFFFF&,"
            "OutlineColour=&H000000&,"
            "BorderStyle=1,"
            "Outline=2,"
            "Shadow=1,"
            "Alignment=2"
            "'"
        )
        logger.info("SubtitleEngine: Burning subtitles onto video.")
        (
            ffmpeg
            .input(safe_video)
            .output(safe_out, vf=vf, c="copy", y=None)
            .global_args('-loglevel', 'error')
            .run(timeout=600)
        )
        logger.info(f"SubtitleEngine: Subtitled video created at {output_path}")
        return safe_out
    except ffmpeg.Error as fe:
        logger.error(f"SubtitleEngine: FFmpeg failed to burn subtitles: {fe.stderr.decode() if hasattr(fe, 'stderr') else fe}")
        return None
    except Exception as e:
        logger.error(f"SubtitleEngine: Subtitles burning error: {e}")
        return None

# --- Helpers ---

def format_srt_time(t: float) -> str:
    """
    Convert seconds to SRT timestamp string.

    Args:
        t: Time in seconds

    Returns:
        SRT time string
    """
    h = int(t // 3600)
    m = int((t % 3600) // 60)
    s = int(t % 60)
    ms = int((t - int(t)) * 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"

def parse_srt(srt_text: str) -> List[Tuple[float, float, str]]:
    """
    Parses SRT into list of (start, end, text).

    Args:
        srt_text: SRT as string

    Returns:
        List of tuples
    """
    import re
    pattern = r"(\d+)\n(\d{2}:\d{2}:\d{2},\d{3})\s+-->\s+(\d{2}:\d{2}:\d{2},\d{3})\n(.*?)(?=\n{2,}|$)"
    entries = re.findall(pattern, srt_text, re.S)
    results = []
    for _, start, end, text in entries:
        s = srt_time_to_secs(start)
        e = srt_time_to_secs(end)
        results.append((s, e, text.strip()))
    return results

def srt_time_to_secs(s: str) -> float:
    """
    Converts SRT timestamp to seconds.

    Args:
        s: Time string 'HH:MM:SS,mmm'

    Returns:
        Time in seconds
    """
    try:
        h, m, rest = s.split(':')
        sec, ms = rest.split(',')
        return int(h) * 3600 + int(m) * 60 + int(sec) + int(ms) / 1000
    except Exception:
        return 0.0

# --- MAIN MODULE TEST ---
if __name__ == "__main__":
    # Demo/test only!
    audio = "test/voice.mp3"
    video = "test/input_video.mp4"
    srt_out = "temp/test_subtitles.srt"
    subtitled_video = "temp/out_video_with_subs.mp4"

    # 1. Generate subtitles (Whisper must be setup)
    subs = generate_subtitles(audio)
    if subs:
        create_srt_file(subs, srt_out)
        result = burn_subtitles(video, srt_out, subtitled_video)
        print("Result:", result)
    else:
        print("Subtitle generation failed or skipped (see logs).")