"""Offline Windows speech by default; Edge speech is an optional opt-in."""

import json
import os
from pathlib import Path
import subprocess
import sys
from .video_editor import run_ffmpeg


def windows_voices():
    if os.name != "nt":
        return []
    script = "$s=New-Object -ComObject SAPI.SpVoice; @($s.GetVoices() | ForEach-Object {$_.GetDescription()}) | ConvertTo-Json -Compress; [void][System.Runtime.InteropServices.Marshal]::ReleaseComObject($s)"
    result = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],
                            capture_output=True, text=True, timeout=30,
                            creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode:
        return []
    data = json.loads(result.stdout.lstrip("\ufeff"))
    return data if isinstance(data, list) else [data]


def synthesize(text, output, settings):
    """Run speech in a child process so a stalled speech engine times out."""
    output = Path(output).resolve()
    text_file = output.with_suffix(".txt")
    text_file.write_text(text, encoding="utf-8")
    provider = settings.get("voice_provider", "windows")
    try:
        if provider == "windows":
            if os.name != "nt":
                raise RuntimeError("Windows narration needs Windows. Select Edge TTS in Settings on other systems.")
            subprocess.run([
                "powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                "-File", str(Path(__file__).with_name("tts_windows.ps1")),
                "-InputFile", str(text_file), "-OutputFile", str(output),
                "-VoiceName", settings.get("voice", ""), "-Rate", str(settings.get("speech_rate", 0)),
            ], check=True, capture_output=True, timeout=180, creationflags=subprocess.CREATE_NO_WINDOW)
        elif provider == "edge":
            raw = output.with_suffix(".mp3")
            subprocess.run([sys.executable, "-m", "edge_tts", "--voice", settings["edge_voice"],
                            "--file", str(text_file), "--write-media", str(raw)],
                           check=True, capture_output=True, timeout=180,
                           creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
            run_ffmpeg(["-i", str(raw), "-ar", "24000", "-ac", "1", str(output)])
            raw.unlink(missing_ok=True)
        else:
            raise ValueError("Only Windows offline speech and optional Edge speech are supported")
    except subprocess.TimeoutExpired as error:
        raise RuntimeError("Speech generation timed out. Try a shorter script or another installed voice.") from error
    except subprocess.CalledProcessError as error:
        raise RuntimeError("Speech generation failed. Check the selected voice and install requirements-optional.txt for Edge speech.") from error
    finally:
        text_file.unlink(missing_ok=True)
    if not output.exists() or output.stat().st_size < 100:
        raise RuntimeError("Speech engine did not create usable audio")
    return output
