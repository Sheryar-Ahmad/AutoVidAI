"""Quota-aware topic discovery. Never label canned suggestions as live trends."""

import json
from datetime import datetime, timedelta, timezone
import xml.etree.ElementTree as ET
import requests
from .database import now


def get_trending_topics(database, settings, count=10):
    region = settings.get("region", "PK").strip().upper()
    cache_key = "youtube:" + region if settings.get("youtube_api_key") else "reddit:documentaries"
    with database.connect() as db:
        row = db.execute("SELECT * FROM trend_cache WHERE category=?", (cache_key,)).fetchone()
    if row and datetime.fromisoformat(row["fetched_at"]) > datetime.now(timezone.utc) - timedelta(hours=6):
        return json.loads(row["topics_json"])[:count]
    headers = {"User-Agent": "AutoVidAI/1.0 (personal desktop research tool)"}
    if settings.get("youtube_api_key"):
        response = requests.get("https://www.googleapis.com/youtube/v3/videos", params={
            "part": "snippet", "chart": "mostPopular", "regionCode": region,
            "maxResults": min(count, 25), "key": settings["youtube_api_key"],
        }, timeout=(10, 30))
        if not response.ok:
            raise RuntimeError(f"YouTube topic lookup returned HTTP {response.status_code}. Check your free quota and API key.")
        topics = [{"title": item["snippet"]["title"], "url": "https://www.youtube.com/watch?v=" + item["id"],
                   "source": f"YouTube most popular ({region})"} for item in response.json().get("items", [])]
    else:
        response = requests.get("https://www.reddit.com/r/Documentaries/hot/.rss", headers=headers, timeout=(10, 30))
        if not response.ok:
            raise RuntimeError(f"Reddit feed returned HTTP {response.status_code}. You can enter a topic yourself, or configure a YouTube API key.")
        root = ET.fromstring(response.content)
        ns = {"a": "http://www.w3.org/2005/Atom"}
        topics = [{"title": entry.findtext("a:title", "", ns),
                   "url": entry.find("a:link", ns).attrib.get("href", ""), "source": "Reddit r/Documentaries hot feed"}
                  for entry in root.findall("a:entry", ns)[:count] if entry.find("a:link", ns) is not None]
    with database.connect() as db:
        db.execute("INSERT OR REPLACE INTO trend_cache(category,topics_json,fetched_at) VALUES(?,?,?)",
                   (cache_key, json.dumps(topics), now()))
    return topics[:count]
