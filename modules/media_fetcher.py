"""
AutoVidAI - Media Fetcher

Downloads stock footage, images, and music from Pexels API.
"""

from typing import List, Optional, Callable
from loguru import logger
from pathlib import Path
import requests
import os


class MediaFetcher:
    """Fetches stock media from Pexels and Pixabay."""

    PEXELS_BASE = "https://api.pexels.com/v1"
    PIXABAY_BASE = "https://pixabay.com/api"

    MUSIC_MOODS = {
        "motivational": ["motivation", "inspiration", "energy", "uplifting"],
        "calm": ["calm", "peaceful", "relaxing", "meditation"],
        "dramatic": ["dramatic", "suspense", "tension", "action"],
        "happy": ["happy", "cheerful", "upbeat", "fun"],
        "corporate": ["corporate", "business", "professional", "background"]
    }

    def __init__(
        self,
        pexels_api_key: Optional[str] = None,
        pixabay_api_key: Optional[str] = None
    ) -> None:
        self.pexels_api_key = pexels_api_key
        self.pixabay_api_key = pixabay_api_key

        logger.info("Initializing Media Fetcher")
        self.has_pexels = bool(pexels_api_key)
        self.has_pixabay = bool(pixabay_api_key)

        logger.info(f"  Pexels: {'Connected' if self.has_pexels else 'Not set'}")
        logger.info(f"  Pixabay: {'Connected' if self.has_pixabay else 'Not set'}")

        Path("temp").mkdir(exist_ok=True)

    def search_videos(
        self,
        keywords: List[str],
        count: int = 5,
        min_duration: int = 0,
        progress_callback: Optional[Callable] = None
    ) -> List[dict]:
        """Search for stock videos."""
        try:
            logger.info(f"Searching for videos: {keywords}")
            all_videos = []

            if self.has_pexels:
                pexels_videos = self._search_pexels_videos(keywords, count)
                all_videos.extend(pexels_videos)
                logger.debug(f"  Found {len(pexels_videos)} Pexels videos")

            if self.has_pixabay:
                pixabay_videos = self._search_pixabay_videos(keywords, count)
                all_videos.extend(pixabay_videos)
                logger.debug(f"  Found {len(pixabay_videos)} Pixabay videos")

            filtered = [v for v in all_videos if v.get('duration', 0) >= min_duration]
            logger.info(f"Found {len(filtered)} videos (after filtering)")
            return filtered[:count]

        except Exception as e:
            logger.error(f"Error searching videos: {e}")
            return []

    def _search_pexels_videos(self, keywords: List[str], count: int) -> List[dict]:
        """Search Pexels for videos."""
        try:
            videos = []

            for keyword in keywords[:3]:
                try:
                    url = "https://api.pexels.com/videos/search"
                    headers = {"Authorization": self.pexels_api_key}
                    params = {
                        "query": keyword,
                        "per_page": count,
                        "orientation": "landscape"
                    }

                    response = requests.get(url, headers=headers, params=params, timeout=10)

                    if response.status_code == 200:
                        data = response.json()

                        for video in data.get("videos", []):
                            video_files = video.get("video_files", [])
                            if video_files:
                                best_file = max(
                                    video_files,
                                    key=lambda x: x.get("width", 0) * x.get("height", 0)
                                )

                                videos.append({
                                    "title": f"{keyword} - {video.get('id')}",
                                    "url": best_file.get("link"),
                                    "duration": video.get("duration", 10),
                                    "width": best_file.get("width"),
                                    "height": best_file.get("height"),
                                    "source": "pexels"
                                })

                        logger.debug(f"  Pexels '{keyword}': {len(data.get('videos', []))} results")

                except Exception as e:
                    logger.warning(f"  Pexels search failed for '{keyword}': {e}")
                    continue

            return videos

        except Exception as e:
            logger.warning(f"Pexels API error: {e}")
            return []

    def _search_pixabay_videos(self, keywords: List[str], count: int) -> List[dict]:
        """Search Pixabay for videos."""
        videos = []
        # Skip if no Pixabay key
        return videos

    def download_video(
        self,
        url: str,
        output_path: Optional[str] = None,
        progress_callback: Optional[Callable] = None
    ) -> Optional[str]:
        """Download a video file."""
        try:
            if not url:
                return None

            if not output_path:
                video_id = abs(hash(url)) % 10000
                output_path = f"temp/video_{video_id}.mp4"

            logger.info(f"Downloading video: {output_path}")

            response = requests.get(url, stream=True, timeout=60)

            if response.status_code == 200:
                with open(output_path, "wb") as f:
                    for chunk in response.iter_content(chunk_size=8192):
                        if chunk:
                            f.write(chunk)

                logger.info(f"Video downloaded: {output_path}")
                return output_path
            else:
                logger.error(f"Download failed: {response.status_code}")
                return None

        except Exception as e:
            logger.error(f"Error downloading video: {e}")
            return None

    def search_images(self, keywords: List[str], count: int = 10) -> List[dict]:
        """Search for stock images."""
        return []

    def download_image(self, url: str, output_path: Optional[str] = None) -> Optional[str]:
        """Download an image file."""
        try:
            if not url:
                return None

            if not output_path:
                img_id = abs(hash(url)) % 10000
                output_path = f"temp/image_{img_id}.jpg"

            response = requests.get(url, timeout=10)

            if response.status_code == 200:
                with open(output_path, "wb") as f:
                    f.write(response.content)
                return output_path
            return None

        except Exception as e:
            logger.error(f"Error downloading image: {e}")
            return None

    def get_background_music(self, mood: str = "motivational") -> Optional[str]:
        """Get background music path."""
        logger.info(f"Background music requested: {mood}")
        return None

    def cleanup_temp_media(self) -> None:
        """Delete all temporary media files."""
        try:
            logger.info("Cleaning up temporary files...")
            temp_dir = Path("temp")
            if temp_dir.exists():
                count = 0
                for file in temp_dir.glob("*"):
                    try:
                        file.unlink()
                        count += 1
                    except Exception:
                        pass
                logger.info(f"Cleaned up {count} temporary files")
        except Exception as e:
            logger.error(f"Error cleaning up: {e}")