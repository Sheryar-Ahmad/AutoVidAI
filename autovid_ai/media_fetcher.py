"""Optional Pexels footage with credits; local artwork is always available."""

from pathlib import Path
from urllib.parse import urlparse
import requests

LICENSE = "https://www.pexels.com/license/"


def fetch_footage(query, key, folder, count=5, progress=None, cancel=None):
    if not key:
        return [], []
    response = requests.get("https://api.pexels.com/v1/videos/search", params={
        "query": query, "per_page": min(count, 8), "orientation": "landscape", "size": "medium",
    }, headers={"Authorization": key}, timeout=(10, 30))
    if response.status_code == 429:
        raise RuntimeError("Pexels free quota reached. Try later or use local media.")
    if response.status_code in (401, 403):
        raise RuntimeError("Pexels rejected the API key. Check Settings.")
    response.raise_for_status()
    paths, credits = [], []
    for video in response.json().get("videos", []):
        if cancel and cancel.is_set():
            break
        files = [f for f in video.get("video_files", []) if f.get("file_type") == "video/mp4" and f.get("width")]
        if not files:
            continue
        candidate = min(files, key=lambda f: abs(f["width"] - 1920))
        target = Path(folder) / f"pexels_{video['id']}.mp4"
        try:
            download(candidate["link"], target, cancel=cancel)
        except requests.RequestException:
            target.unlink(missing_ok=True)
            continue
        paths.append(target)
        credits.append({"creator": video.get("user", {}).get("name", "Pexels contributor"),
                        "url": video["url"], "license": LICENSE})
        if progress:
            progress(35, f"Downloaded {len(paths)} clips from Pexels")
    return paths, credits


def download(url, path, cancel=None, max_bytes=150_000_000):
    parsed = urlparse(url)
    # Only accept the media hosts returned by this integration.
    if parsed.scheme != "https" or not (parsed.hostname or "").endswith(".pexels.com"):
        raise ValueError("Unexpected Pexels media host")
    total = 0
    try:
        with requests.get(url, stream=True, timeout=(10, 30), allow_redirects=False) as response:
            response.raise_for_status()
            if response.is_redirect:
                raise ValueError("Unexpected media redirect")
            with Path(path).open("wb") as file:
                for part in response.iter_content(64 * 1024):
                    if cancel and cancel.is_set():
                        raise RuntimeError("Download cancelled")
                    total += len(part)
                    if total > max_bytes:
                        raise RuntimeError("Stock clip exceeds the download size limit")
                    file.write(part)
    except Exception:
        Path(path).unlink(missing_ok=True)
        raise
    return path
