"""Memory-bounded FFmpeg rendering, title artwork and social video exports."""

import os
from pathlib import Path
import subprocess
import tempfile
import time
import wave
import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont


class Cancelled(RuntimeError):
    pass


def run_ffmpeg(arguments, cwd=None, cancel=None):
    """Never invoke a shell; retain stderr on disk instead of filling a pipe."""
    command = [imageio_ffmpeg.get_ffmpeg_exe(), "-hide_banner", "-y", "-nostdin", *map(str, arguments)]
    with tempfile.TemporaryFile() as errors:
        process = subprocess.Popen(command, cwd=cwd, stdout=subprocess.DEVNULL, stderr=errors,
                                   creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
        try:
            while process.poll() is None:
                if cancel and cancel.is_set():
                    raise Cancelled("Cancelled by user")
                time.sleep(0.15)
            if process.returncode:
                errors.seek(max(0, errors.tell() - 3000))
                raise RuntimeError("FFmpeg failed: " + errors.read().decode("utf-8", errors="replace")[-2500:])
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()


def audio_duration(path):
    with wave.open(str(path), "rb") as audio:
        return audio.getnframes() / audio.getframerate()


def font(size, bold=False):
    candidates = [
        Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / ("segoeuib.ttf" if bold else "segoeui.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
    ]
    for candidate in candidates:
        if candidate.exists():
            return ImageFont.truetype(str(candidate), size)
    return ImageFont.load_default(size=size)


def wrap_text(draw, text, face, width):
    lines, current = [], ""
    for word in text.split():
        trial = (current + " " + word).strip()
        if draw.textlength(trial, font=face) > width and current:
            lines.append(current)
            current = word
        else:
            current = trial
    if current:
        lines.append(current)
    return lines


def make_card(path, topic, body="", number=0, size=(1920, 1080)):
    """Draw original artwork, without downloaded images or ImageMagick."""
    width, height = size
    image = Image.new("RGB", size, "#101827")
    draw = ImageDraw.Draw(image)
    scale = width / 1920
    draw.rectangle((0, 0, width, int(height * .025)), fill="#53c9b5")
    draw.ellipse((width * .67, -height * .4, width * 1.25, height * .65), fill="#182b41")
    x, y = int(width * .07), int(height * .14)
    small, title, content = font(int(27 * scale)), font(int(74 * scale), True), font(int(43 * scale))
    draw.text((x, y), "AUTOVIDAI  /  " + (f"CHAPTER {number:02d}" if number else "EXPLAINED"), font=small, fill="#53c9b5")
    y += int(90 * scale)
    lines = wrap_text(draw, topic, title, width * .85)
    # Shrink long titles instead of cutting off words.
    while len(lines) > 3 and title.size > 30:
        title = font(title.size - 4, True)
        lines = wrap_text(draw, topic, title, width * .85)
    for line in lines:
        draw.text((x, y), line, font=title, fill="#f3f6fb")
        y += int(title.size * 1.3)
    if body:
        y += int(40 * scale)
        body_lines = wrap_text(draw, body, content, width * .8)
        while len(body_lines) * content.size * 1.35 > height * .78 - y and content.size > 20:
            content = font(content.size - 2)
            body_lines = wrap_text(draw, body, content, width * .8)
        for line in body_lines:
            draw.text((x, y), line, font=content, fill="#aebfd2")
            y += int(content.size * 1.35)
    draw.text((x, int(height * .88)), "LEARN SOMETHING USEFUL", font=small, fill="#8699b0")
    image.save(path)
    return path


def render_video(folder, scenes, options, progress, cancel):
    """Encode one scene at a time, then combine narration and optional music."""
    folder = Path(folder)
    portrait = options.get("format") == "Vertical 9:16"
    width, height = (1080, 1920) if portrait else (1920, 1080)
    rendered = []
    for index, scene in enumerate(scenes):
        if cancel.is_set():
            raise Cancelled("Cancelled by user")
        duration = scene["duration"]
        if scene.get("animation"):
            from .animation_engine import render_scene
            target = folder / f"render_{index:03d}.mp4"
            render_scene(scene,target,(width,height),cancel,
                         progress=lambda fraction: progress(40+int(45*(index+fraction)/len(scenes)),f"Animating scene {index+1}/{len(scenes)}"))
            rendered.append(target)
            continue
        source = scene["media"]
        inputs = (["-loop", "1"] if source.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"} else ["-stream_loop", "-1"])
        fade = min(.25, duration / 4)
        filters = (f"scale={width}:{height}:force_original_aspect_ratio=increase,"
                   f"crop={width}:{height},setsar=1,fps=30,"
                   f"fade=t=in:st=0:d={fade},fade=t=out:st={max(0,duration-fade):.3f}:d={fade}")
        target = folder / f"render_{index:03d}.mp4"
        run_ffmpeg([*inputs, "-i", source, "-t", f"{duration:.6f}", "-vf", filters,
                    "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
                    "-pix_fmt", "yuv420p", "-threads", "2", target], cancel=cancel)
        rendered.append(target)
        progress(40 + int(45 * (index + 1) / len(scenes)), f"Editing scene {index+1}/{len(scenes)}")
    # Fixed generated filenames keep the concat and filter syntax safe on Windows.
    (folder / "video_list.txt").write_text("\n".join(f"file '{p.name}'" for p in rendered), encoding="utf-8")
    (folder / "audio_list.txt").write_text("\n".join(f"file '{s['audio'].name}'" for s in scenes), encoding="utf-8")
    run_ffmpeg(["-f", "concat", "-safe", "0", "-i", "audio_list.txt", "-c:a", "pcm_s16le", "narration.wav"], cwd=folder, cancel=cancel)
    run_ffmpeg(["-f", "concat", "-safe", "0", "-i", "video_list.txt", "-c", "copy", "joined.mp4"], cwd=folder, cancel=cancel)
    args = ["-i", "joined.mp4", "-i", "narration.wav"]
    music = options.get("music", "")
    if music:
        args += ["-stream_loop", "-1", "-i", str(Path(music).resolve()), "-filter_complex",
                 "[1:a]acompressor=threshold=0.125:ratio=2.5:attack=15:release=150:makeup=1.5[n];[2:a]volume=0.15[m];[n][m]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.89[a]", "-map", "0:v", "-map", "[a]"]
    else:
        args += ["-map", "0:v", "-map", "1:a", "-af", "acompressor=threshold=0.125:ratio=2.5:attack=15:release=150:makeup=1.5,alimiter=limit=0.89"]
    if options.get("subtitles", True):
        args += ["-vf", "ass=captions.ass", "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-threads", "2"]
    else:
        args += ["-c:v", "copy"]
    progress(88, "Adding captions and mastering audio")
    run_ffmpeg([*args, "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-pix_fmt", "yuv420p",
                "-t", f"{sum(s['duration'] for s in scenes):.6f}", "-movflags", "+faststart", "final.mp4"], cwd=folder, cancel=cancel)
    return folder / "final.mp4"


def export_vertical(source, target, cancel=None):
    """Crop a reviewed video for manual social uploads; do not post it."""
    run_ffmpeg(["-i", str(Path(source).resolve()), "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-c:a", "copy",
                "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(Path(target).resolve())], cancel=cancel)
    return target
