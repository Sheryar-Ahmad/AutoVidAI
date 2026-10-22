"""Sentence audio boundaries are measured; within-sentence caption timing is estimated."""

import re
from pathlib import Path


def chunks(text, max_words=45):
    parts = re.split(r"(?<=[.!?])\s+|\n\s*\n", text.strip())
    result, current = [], []
    for part in parts:
        words = part.split()
        while words:
            room = max_words - len(current)
            current.extend(words[:room])
            words = words[room:]
            if len(current) >= max_words:
                result.append(" ".join(current))
                current = []
        if len(current) >= 20:
            result.append(" ".join(current))
            current = []
    if current:
        result.append(" ".join(current))
    return result


def stamp(seconds, ass=False):
    units = 100 if ass else 1000
    ticks = round(seconds * units)
    hours, ticks = divmod(ticks, 3600 * units)
    minutes, ticks = divmod(ticks, 60 * units)
    sec, fraction = divmod(ticks, units)
    return f"{hours}:{minutes:02d}:{sec:02d}.{fraction:02d}" if ass else f"{hours:02d}:{minutes:02d}:{sec:02d},{fraction:03d}"


def ass_text(text):
    # ASS override sequences must never be interpreted from the script.
    return text.replace("\\", " ").replace("{", "(").replace("}", ")").replace("\n", " ")


def write_subtitles(scenes, folder, portrait=False, fast=False):
    folder = Path(folder)
    width, height = (1080, 1920) if portrait else (1920, 1080)
    events, srt, offset, number = [], [], 0.0, 1
    for scene in scenes:
        words = scene["text"].split()
        group_size = 5 if fast else 7
        for start in range(0, len(words), group_size):
            end = min(start + group_size, len(words))
            begin_time = offset + scene["duration"] * start / len(words)
            end_time = offset + scene["duration"] * end / len(words)
            caption = " ".join(words[start:end])
            srt.append(f"{number}\n{stamp(begin_time)} --> {stamp(end_time)}\n{caption}\n")
            events.append(f"Dialogue: 0,{stamp(begin_time, True)},{stamp(end_time, True)},Default,,0,0,0,,{ass_text(caption)}")
            number += 1
        offset += scene["duration"]
    margin = 240 if fast and portrait else 80
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
WrapStyle: 0
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial,52,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,3,3,0,2,70,70,{margin},1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    (folder / "captions.srt").write_text("\n".join(srt), encoding="utf-8")
    (folder / "captions.ass").write_text(header + "\n".join(events), encoding="utf-8")
    return offset
