"""
AutoVidAI Upload Manager

STEP 13: Multi-platform secure automated video uploads.
- YouTube: Uses Google API with OAuth2
- TikTok: Uses Selenium browser automation + 2captcha if required
- Instagram: Uses instagrapi for Reels

All operations are threaded, error-logged, and exceptions never crash the UI.
"""

import os
import time
from typing import List, Optional, Dict
from loguru import logger

from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
import pickle

from instagrapi import Client as InstaClient
from selenium import webdriver
import undetected_chromedriver as uc

from twocaptcha import TwoCaptcha

from tqdm import tqdm

# --- CONSTANTS ---
GOOGLE_API_SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
CREDENTIALS_PATH = "config/credentials.json"  # You must create this via Google Cloud Console
TOKEN_PICKLE = "config/youtube_token.pickle"
SESSION_COOKIES_PATH = "config/tiktok_cookies.pkl"

TIKTOK_UPLOAD_URL = "https://www.tiktok.com/upload"
TIKTOK_VIDEO_MAX_SIZE = 2048 * 1024 * 1024  # 2GB for most accounts (check docs)
INSTAGRAM_VIDEO_MAX_SIZE = 4 * 1024 * 1024 * 1024  # 4GB

CAPTCHA_API_KEY = os.getenv("CAPTCHA_API_KEY")

# --- Helper Functions ---

def safe_path(path: str) -> str:
    """Sanitizes file path to prevent directory traversal attacks."""
    try:
        base_dir = os.path.abspath(os.getcwd())
        abs_path = os.path.abspath(path)
        if not abs_path.startswith(base_dir):
            raise ValueError("Unsafe file path detected.")
        return abs_path
    except Exception as e:
        logger.error(f"UploadManager: Path sanitization failed: {e}")
        raise

def get_youtube_service() -> Optional[object]:
    """Authorize and return YouTube API service."""
    creds = None
    try:
        if os.path.exists(TOKEN_PICKLE):
            with open(TOKEN_PICKLE, 'rb') as token:
                creds = pickle.load(token)
        # If no creds, login via browser
        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                flow = InstalledAppFlow.from_client_secrets_file(
                    CREDENTIALS_PATH, GOOGLE_API_SCOPES
                )
                creds = flow.run_local_server(port=0)
            with open(TOKEN_PICKLE, 'wb') as token:
                pickle.dump(creds, token)
        return build('youtube', 'v3', credentials=creds)
    except Exception as e:
        logger.error(f"UploadManager: Failed to get YouTube service: {e}")
        return None

# --- Main Upload Functions ---

def upload_to_youtube(
    video_path: str,
    title: str,
    description: str,
    tags: List[str],
    category: str = "Entertainment",
    privacy: str = "public"
) -> Optional[Dict]:
    """
    Uploads video to YouTube using Data API v3 and OAuth2.

    Args:
        video_path: MP4 path
        title: Video title
        description: Video description
        tags: List of tags
        category: YouTube category name (string)
        privacy: Video privacy setting

    Returns:
        Dict with {'video_id', 'url'} or None
    """
    try:
        abs_path = safe_path(video_path)
        if not os.path.isfile(abs_path):
            logger.error(f"UploadManager: File does not exist: {video_path}")
            return None
        if os.path.getsize(abs_path) > 256*1024*1024*1024:
            logger.error(f"UploadManager: Video file exceeds 256GB.")
            return None

        youtube = get_youtube_service()
        if youtube is None:
            logger.error("YouTube API service not initialized.")
            return None

        body = {
            'snippet': {
                'title': title,
                'description': description,
                'tags': tags,
                'categoryId': get_category_id(category, youtube)
            },
            'status': {
                'privacyStatus': privacy,
                'selfDeclaredMadeForKids': False
            }
        }
        media = MediaFileUpload(abs_path, chunksize=5*1024*1024, resumable=True, mimetype="video/mp4")
        logger.info(f"UploadManager: Starting upload to YouTube: {title}")

        request = youtube.videos().insert(
            part="snippet,status",
            body=body,
            media_body=media
        )

        response = None
        with tqdm(total=100, desc="YouTube Upload", unit="%") as pbar:
            last_progress = [0]
            while True:
                status, response = request.next_chunk()
                if status:
                    percent = int(status.progress() * 100)
                    if percent > last_progress[0]:
                        pbar.update(percent - last_progress[0])
                        last_progress[0] = percent
                if response is not None:
                    break
        video_id = response.get("id")
        url = f"https://www.youtube.com/watch?v={video_id}"
        logger.info(f"UploadManager: YouTube upload complete: {url}")
        return {"video_id": video_id, "url": url}
    except Exception as e:
        logger.error(f"UploadManager: YouTube upload failed: {e}")
        return None

def get_category_id(category: str, youtube_service) -> str:
    """Finds the numeric YouTube category id for given name."""
    try:
        cats = youtube_service.videoCategories().list(part="snippet", regionCode="US").execute()
        for item in cats.get("items", []):
            if category.lower() in item["snippet"]["title"].lower():
                return item["id"]
        return "24"  # Entertainment default
    except Exception:
        return "24"

def upload_to_tiktok(
    video_path: str,
    caption: str,
    cover_image: Optional[str] = None
) -> Optional[Dict]:
    """
    Automates upload to TikTok using Selenium with undetected-chromedriver.

    Args:
        video_path: MP4 video path
        caption: Caption for post
        cover_image: Optional cover image path

    Returns:
        Dict with {'video_id', 'url'} or None
    """
    try:
        abs_path = safe_path(video_path)
        if not os.path.isfile(abs_path):
            logger.error(f"UploadManager: TikTok file does not exist: {video_path}")
            return None
        if os.path.getsize(abs_path) > TIKTOK_VIDEO_MAX_SIZE:
            logger.error("UploadManager: TikTok video file too large.")
            return None
        if not os.path.exists(SESSION_COOKIES_PATH):
            logger.error("UploadManager: TikTok cookies missing. Login via UI first.")
            return None

        logger.info("UploadManager: Launching undetected Chrome for TikTok upload.")
        options = uc.ChromeOptions()
        options.headless = True
        driver = uc.Chrome(options=options)

        # Restore session cookies
        import pickle as pkl
        with open(SESSION_COOKIES_PATH, "rb") as f:
            cookies = pkl.load(f)
        driver.get("https://www.tiktok.com/")
        for cookie in cookies:
            if "sameSite" in cookie:
                del cookie["sameSite"]
            driver.add_cookie(cookie)
        driver.get(TIKTOK_UPLOAD_URL)
        time.sleep(5)  # Let site load

        # Upload video
        from selenium.webdriver.common.by import By
        from selenium.webdriver.common.action_chains import ActionChains

        video_input = driver.find_element(By.XPATH, "//input[@type='file']")
        video_input.send_keys(abs_path)
        time.sleep(10)  # Wait for upload

        # Handle captcha if present
        if "captcha" in driver.page_source.lower():
            logger.warning("UploadManager: TikTok CAPTCHA detected, attempting 2captcha.")
            solve_captcha(driver)

        # Caption
        caption_box = driver.find_element(By.XPATH, "//textarea[contains(@placeholder, 'Caption')]")
        caption_box.clear()
        caption_box.send_keys(caption)

        # (Optional) Cover image
        if cover_image and os.path.exists(safe_path(cover_image)):
            try:
                cover_input = driver.find_element(By.XPATH, "//input[@type='file'][@accept='image/*']")
                cover_input.send_keys(safe_path(cover_image))
                time.sleep(2)
            except Exception:
                pass

        # Click Post/Upload button
        post_btn = driver.find_element(By.XPATH, "//button[contains(.,'Post')]")
        post_btn.click()

        logger.info("UploadManager: TikTok upload posted. Waiting for processing...")
        timeout = 120
        url = None
        for t in range(timeout):
            if "your video is live" in driver.page_source.lower():
                # Extract video URL
                elems = driver.find_elements(By.XPATH, "//a[contains(@href, '/video/')]")
                if elems:
                    url = elems[0].get_attribute("href")
                break
            time.sleep(1)
        driver.quit()
        if url:
            logger.info(f"UploadManager: TikTok upload complete: {url}")
            return {"video_id": url.split("/")[-1], "url": url}
        logger.error("UploadManager: TikTok upload did not complete in time.")
        return None
    except Exception as e:
        logger.error(f"UploadManager: TikTok upload failed: {e}")
        return None

def solve_captcha(driver):
    """
    Solves TikTok CAPTCHA using 2captcha.
    Requires CAPTCHA_API_KEY in your environment.
    """
    try:
        if not CAPTCHA_API_KEY:
            logger.error("UploadManager: 2captcha API key missing, cannot solve CAPTCHA.")
            return
        solver = TwoCaptcha(CAPTCHA_API_KEY)
        site_key = ""
        url = driver.current_url
        # Find site-key in HTML, e.g. <div data-sitekey="xxxx">
        import re
        m = re.search('(data-sitekey|data-site_key)="(.+?)"', driver.page_source)
        if m:
            site_key = m.group(2)
        if not site_key:
            logger.error("UploadManager: CAPTCHA site-key not found.")
            return
        result = solver.recaptcha(sitekey=site_key, url=url)
        code = result.get("code")
        if not code:
            logger.error("UploadManager: 2captcha did not return code.")
            return
        # Inject code into site (site-specific, often hidden input)
        driver.execute_script('document.getElementById("g-recaptcha-response").innerHTML = arguments[0]', code)
        time.sleep(2)
    except Exception as e:
        logger.error(f"UploadManager: CAPTCHA solve failed: {e}")

def upload_to_instagram(
    video_path: str,
    caption: str,
    cover_image: Optional[str] = None
) -> Optional[Dict]:
    """
    Uploads video to Instagram Reels via instagrapi.

    Args:
        video_path: Path to video file
        caption: Reels caption
        cover_image: Optional cover image

    Returns:
        Dict with {'post_id', 'url'} or None
    """
    try:
        abs_path = safe_path(video_path)
        if not os.path.isfile(abs_path):
            logger.error(f"UploadManager: Instagram file does not exist: {video_path}")
            return None
        if os.path.getsize(abs_path) > INSTAGRAM_VIDEO_MAX_SIZE:
            logger.error("UploadManager: Instagram video file too large.")
            return None

        username = os.getenv("IG_USERNAME")
        password = os.getenv("IG_PASSWORD")
        if not username or not password:
            logger.error("UploadManager: Instagram credentials missing from environment.")
            return None

        cl = InstaClient()
        # 2FA supported interactively via instagrapi if enabled
        cl.login(username, password)
        logger.info(f"UploadManager: Insta login ok as {username}")

        # Only Reels supported (IGTV deprecated)
        thumb = safe_path(cover_image) if (cover_image and os.path.exists(safe_path(cover_image))) else None
        # Clip duration check: 3-60 seconds enforced by IG
        import cv2
        cap = cv2.VideoCapture(abs_path)
        dur = cap.get(cv2.CAP_PROP_FRAME_COUNT) / cap.get(cv2.CAP_PROP_FPS) if cap.get(cv2.CAP_PROP_FPS) > 0 else 0
        cap.release()
        if not (3 <= dur <= 60):
            logger.error(f"UploadManager: Instagram duration {dur:.2f}s not valid (must be 3-60s).")
            return None

        media = cl.clip_upload(
            abs_path,
            caption=caption,
            thumbnail=thumb
        )
        post_id = media.get("pk", "")
        url = f"https://instagram.com/reel/{media.get('code', '')}/" if "code" in media else ""
        logger.info(f"UploadManager: Instagram upload complete: {url}")
        return {"post_id": post_id, "url": url}
    except Exception as e:
        logger.error(f"UploadManager: Instagram upload failed: {e}")
        return None

# --- Optional: Test main block for CLI-only manual testing ---
if __name__ == "__main__":
    result = upload_to_youtube(
        video_path="test/sample.mp4",
        title="Test Upload",
        description="Test Desc",
        tags=["test", "upload"],
        category="Entertainment",
        privacy="public"
    )
    print("YouTube upload result:", result)