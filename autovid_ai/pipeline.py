"""Single-worker video jobs with progress, cancellation and durable history."""

from concurrent.futures import ThreadPoolExecutor
import json
import logging
from pathlib import Path
import queue
import re
import shutil
import threading
from .paths import DATA
from .script_generator import metadata
from .subtitle_engine import chunks, write_subtitles
from .video_editor import Cancelled, audio_duration, make_card, render_video
from .voice_engine import synthesize
from .media_fetcher import fetch_footage

LOG = logging.getLogger(__name__)


def validate_options(options):
    topic = str(options.get("topic", "")).strip()
    script = str(options.get("script", "")).strip()
    if not topic or len(topic) > 200:
        raise ValueError("Enter a topic between 1 and 200 characters")
    if not 5 <= len(script.split()) <= 1800:
        raise ValueError("Use a narration script between 5 and 1,800 words")
    if not options.get("reviewed"):
        raise ValueError("Review the script and media rights before creating the video")
    if options.get("format", "Landscape 16:9") not in {"Landscape 16:9", "Vertical 9:16"}:
        raise ValueError("Choose a supported video format")
    for media in options.get("media", []):
        path = Path(media)
        if not path.is_file() or path.suffix.lower() not in {".mp4", ".mov", ".mkv", ".png", ".jpg", ".jpeg", ".webp"}:
            raise ValueError("Local media must be a video or image file")
    if options.get("music") and not Path(options["music"]).is_file():
        raise ValueError("Choose an existing music file")
    return {**options, "topic": topic, "script": script}


class JobQueue:
    def __init__(self, database, settings):
        self.database, self.settings = database, settings
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="autovid-render")
        self.events = queue.Queue()
        self.cancels = {}

    def submit(self, options):
        options = validate_options(options)
        video_id = self.database.create(options)
        cancel = threading.Event()
        self.cancels[video_id] = cancel
        self.pool.submit(self.run, video_id, options, self.settings.load(), cancel)
        return video_id

    def cancel(self, video_id):
        if video_id in self.cancels:
            self.cancels[video_id].set()

    def progress(self, video_id, value, message):
        self.database.update(video_id, progress=value, message=message)
        self.events.put((video_id, value, message))

    def run(self, video_id, options, settings, cancel):
        temp = DATA / "temp" / f"job_{video_id}"
        output = DATA / "output" / f"video_{video_id:05d}"
        temp.mkdir(parents=True, exist_ok=True)
        progress = lambda value, message: self.progress(video_id, value, message)
        try:
            if cancel.is_set():
                raise Cancelled("Cancelled by user")
            if shutil.disk_usage(temp).free < 1_000_000_000:
                raise RuntimeError("At least 1 GB of free disk space is needed to render safely")
            self.database.update(video_id, status="processing")
            progress(1, "Generating offline narration" if settings["voice_provider"] == "windows" else "Generating Edge narration")
            scenes = []
            parts = chunks(options["script"])
            for index, text in enumerate(parts):
                if cancel.is_set():
                    raise Cancelled("Cancelled by user")
                audio = synthesize(text, temp / f"voice_{index:03d}.wav", settings)
                duration = audio_duration(audio)
                if duration <= 0:
                    raise RuntimeError("Narration has zero duration")
                scenes.append({"text": text, "audio": audio, "duration": duration})
                progress(3 + int(27 * (index+1) / len(parts)), f"Narrating scene {index+1}/{len(parts)}")
            media = [Path(p).resolve() for p in options.get("media", [])]
            credits = []
            if options.get("stock"):
                try:
                    stock, credits = fetch_footage(options.get("keywords") or options["topic"], settings["pexels_key"], temp,
                                                   progress=progress, cancel=cancel)
                    media.extend(stock)
                except Exception:
                    # Don't log request URLs: external APIs can put keys in query strings.
                    LOG.warning("Pexels unavailable; continuing with local media or artwork")
                    progress(35, "Pexels unavailable; using local media or original cards")
            portrait = options.get("format") == "Vertical 9:16"
            for index, scene in enumerate(scenes):
                if media:
                    scene["media"] = media[index % len(media)]
                else:
                    card = temp / f"card_{index:03d}.png"
                    summary = re.split(r"(?<=[.!?])\s+", scene["text"], maxsplit=1)[0]
                    make_card(card, options["topic"], summary, index+1,
                              size=(1080, 1920) if portrait else (1920, 1080))
                    scene["media"] = card
            duration = write_subtitles(scenes, temp, portrait)
            final = render_video(temp, scenes, options, progress, cancel)
            output.mkdir(parents=True, exist_ok=True)
            title_data = metadata(options["topic"], options["script"], options.get("sources", ""))
            if credits:
                title_data["description"] += "\n\nFootage provided by Pexels: https://www.pexels.com\n" + "\n".join(f"{c['creator']}: {c['url']}" for c in credits)
            (output / "metadata.json").write_text(json.dumps(title_data, indent=2, ensure_ascii=False), encoding="utf-8")
            (output / "script.txt").write_text(options["script"], encoding="utf-8")
            (output / "credits.json").write_text(json.dumps({"stock": credits, "local_media": options.get("media", []),
                "music": options.get("music", ""), "research_sources": options.get("sources", ""),
                "caption_timing": "Measured scene audio; word positions estimated within each scene"}, indent=2), encoding="utf-8")
            make_card(output / "thumbnail.png", options["topic"], size=(1280, 720))
            for name in ("captions.srt", "captions.ass", "narration.wav"):
                shutil.copy2(temp / name, output / name)
            shutil.move(str(final), str(output / "video.mp4"))
            result = {"video": str(output / "video.mp4"), "folder": str(output), "duration": duration,
                      "thumbnail": str(output / "thumbnail.png"), "metadata": title_data, "api_cost_usd": 0}
            self.database.update(video_id, status="created", result=result)
            progress(100, "Ready to preview. Nothing has been uploaded.")
            LOG.info("Video %s rendered successfully", video_id)
        except Cancelled:
            self.database.update(video_id, status="cancelled", message="Cancelled")
            self.events.put((video_id, 0, "Cancelled"))
        except Exception as error:
            self.database.update(video_id, status="failed", message=str(error)[:3000])
            self.events.put((video_id, 0, str(error)[:3000]))
            LOG.error("Video %s failed (%s)", video_id, type(error).__name__)
        finally:
            shutil.rmtree(temp, ignore_errors=True)
            self.cancels.pop(video_id, None)

    def close(self):
        for cancel in list(self.cancels.values()):
            cancel.set()
        self.pool.shutdown(wait=False, cancel_futures=True)
