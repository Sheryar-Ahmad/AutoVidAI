"""
AutoVidAI - Trend Engine

Finds trending topics using:
- Google Trends (pytrends)
- YouTube Data API
- Caches results to database
- Handles API errors gracefully
"""

from typing import List, Tuple, Optional
from loguru import logger
from datetime import datetime, timedelta
import os
from pathlib import Path

from pytrends.request import TrendReq
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError


class TrendEngine:
    """Engine for discovering and caching trending topics."""

    # Fallback topics if APIs fail
    FALLBACK_TOPICS = [
        ("Motivation", 85, "motivational"),
        ("Success Stories", 78, "personal_development"),
        ("How to be Productive", 72, "productivity"),
        ("Self-Help Tips", 68, "personal_development"),
        ("Wealth Building", 65, "finance"),
        ("Health and Fitness", 88, "health"),
        ("Technology News", 82, "technology"),
        ("Artificial Intelligence", 79, "technology"),
        ("Machine Learning", 75, "technology"),
        ("Personal Growth", 70, "personal_development")
    ]

    def __init__(
        self,
        db_manager,
        youtube_api_key: Optional[str] = None
    ) -> None:
        """
        Initialize trend engine.

        Args:
            db_manager: Database manager instance
            youtube_api_key: YouTube API key (optional)
        """
        self.db_manager = db_manager
        self.youtube_api_key = youtube_api_key
        self.pytrends = None
        self.youtube_client = None

        logger.info("📊 Initializing Trend Engine")

        self._initialize_clients()

    def _initialize_clients(self) -> None:
        """Initialize API clients."""
        try:
            # Initialize Google Trends
            try:
                self.pytrends = TrendReq(hl="en-US", tz=360)
                logger.debug("✅ Google Trends client initialized")
            except Exception as e:
                logger.warning(f"⚠️ Google Trends failed: {e}")
                self.pytrends = None

            # Initialize YouTube API
            if self.youtube_api_key:
                try:
                    self.youtube_client = build(
                        "youtube",
                        "v3",
                        developerKey=self.youtube_api_key,
                        cache_discovery=False
                    )
                    logger.debug("✅ YouTube API client initialized")
                except Exception as e:
                    logger.warning(f"⚠️ YouTube API failed: {e}")
                    self.youtube_client = None
            else:
                logger.debug("⚠️ YouTube API key not provided")

        except Exception as e:
            logger.error(f"❌ Failed to initialize clients: {e}")

    def get_trending_topics(
        self,
        category: str = "general",
        count: int = 10,
        use_cache: bool = True
    ) -> List[Tuple[str, int, str]]:
        """
        Get trending topics.

        Args:
            category: Topic category (general, technology, health, finance, etc.)
            count: Number of topics to return
            use_cache: Use cached results if available

        Returns:
            List of tuples: (topic_name, popularity_score, category)
        """
        try:
            logger.info(f"🔍 Fetching trending topics for category: {category}")

            # Check cache first
            if use_cache:
                cached = self._get_cached_trends(category)
                if cached:
                    logger.info(f"✅ Returning {len(cached)} cached trends")
                    return cached[:count]

            # Try Google Trends first
            trends = self._get_google_trends(category)
            
            # If Google Trends fails, try YouTube
            if not trends:
                trends = self._get_youtube_trending()

            # If both fail, use fallback
            if not trends:
                logger.warning("⚠️ Using fallback topics")
                trends = self.FALLBACK_TOPICS

            # Cache the results
            self._cache_trends(category, trends)

            logger.info(f"✅ Retrieved {len(trends)} trends")
            return trends[:count]

        except Exception as e:
            logger.error(f"❌ Error getting trending topics: {e}")
            return self.FALLBACK_TOPICS[:count]

    def _get_google_trends(self, category: str) -> List[Tuple[str, int, str]]:
        """
        Get trends from Google Trends.

        Args:
            category: Category to search

        Returns:
            List of trending topics with scores
        """
        try:
            if not self.pytrends:
                logger.warning("⚠️ Google Trends client not available")
                return []

            logger.debug(f"🔍 Querying Google Trends for: {category}")

            # Map categories to Google Trends queries
            queries = {
                "general": ["trending today", "top searches"],
                "technology": ["artificial intelligence", "machine learning", "software"],
                "health": ["health tips", "fitness", "wellness"],
                "finance": ["investing", "cryptocurrency", "stocks"],
                "motivational": ["motivation", "success", "personal growth"],
                "personal_development": ["self help", "personal growth", "productivity"],
                "productivity": ["productivity hacks", "time management", "efficiency"],
                "business": ["business", "entrepreneurship", "startups"],
                "education": ["learning", "online courses", "education"],
                "entertainment": ["movies", "music", "entertainment"]
            }

            search_query = queries.get(category, queries["general"])

            trends = []
            for query in search_query[:2]:
                try:
                    self.pytrends.build_payload(
                        kw_list=[query],
                        timeframe="now 7-d",
                        geo=""
                    )

                    # Get interest over time
                    interest_df = self.pytrends.interest_over_time()
                    
                    if not interest_df.empty:
                        avg_interest = int(interest_df[query].mean())
                        trends.append((query, avg_interest, category))
                        logger.debug(f"  📌 {query}: {avg_interest}")

                except Exception as e:
                    logger.debug(f"  Error querying '{query}': {e}")
                    continue

            return trends

        except Exception as e:
            logger.error(f"❌ Google Trends error: {e}")
            return []

    def _get_youtube_trending(self) -> List[Tuple[str, int, str]]:
        """
        Get trending videos from YouTube API.

        Returns:
            List of trending topics
        """
        try:
            if not self.youtube_client:
                logger.warning("⚠️ YouTube client not available")
                return []

            logger.debug("🔍 Querying YouTube trending videos")

            trends = []
            
            # Get trending videos
            request = self.youtube_client.videos().list(
                part="snippet,statistics",
                chart="trendingvideos",
                regionCode="US",
                maxResults=10,
                videoCategoryId="0"
            )

            response = request.execute()

            for item in response.get("items", [])[:5]:
                title = item["snippet"]["title"]
                view_count = int(item["statistics"].get("viewCount", 0))

                # Normalize view count to 0-100 scale
                popularity = min(100, (view_count // 10000))

                trends.append((title, popularity, "youtube"))
                logger.debug(f"  📌 {title}: {popularity}")

            return trends

        except HttpError as e:
            logger.warning(f"⚠️ YouTube API error: {e}")
            return []
        except Exception as e:
            logger.error(f"❌ YouTube trending error: {e}")
            return []

    def search_topic_popularity(self, topic: str) -> int:
        """
        Search popularity score for a specific topic.

        Args:
            topic: Topic to search

        Returns:
            Popularity score (0-100)
        """
        try:
            logger.debug(f"📊 Searching popularity for: {topic}")

            if not self.pytrends:
                logger.warning("⚠️ Google Trends not available")
                return 50  # Default score

            self.pytrends.build_payload(
                kw_list=[topic],
                timeframe="now 7-d"
            )

            interest_df = self.pytrends.interest_over_time()

            if not interest_df.empty:
                popularity = int(interest_df[topic].mean())
                logger.debug(f"✅ {topic} popularity: {popularity}")
                return popularity

            return 50  # Default if empty

        except Exception as e:
            logger.warning(f"⚠️ Error searching popularity: {e}")
            return 50

    def get_related_keywords(self, topic: str, count: int = 5) -> List[str]:
        """
        Get related keywords for a topic.

        Args:
            topic: Topic to search
            count: Number of keywords to return

        Returns:
            List of related keywords
        """
        try:
            logger.debug(f"🔗 Searching related keywords for: {topic}")

            if not self.pytrends:
                logger.warning("⚠️ Google Trends not available")
                return []

            self.pytrends.build_payload(
                kw_list=[topic],
                timeframe="now 7-d"
            )

            related = self.pytrends.related_queries()
            
            if related and topic in related:
                queries = related[topic].get("top", [])
                keywords = [q["query"] for q in queries[:count]]
                logger.debug(f"✅ Found {len(keywords)} related keywords")
                return keywords

            return []

        except Exception as e:
            logger.warning(f"⚠️ Error getting related keywords: {e}")
            return []

    def get_youtube_trending(
        self,
        category_id: str = "0",
        count: int = 10
    ) -> List[Tuple[str, int]]:
        """
        Get trending videos from YouTube.

        Args:
            category_id: YouTube category ID (0 = all)
            count: Number of videos to return

        Returns:
            List of (video_title, view_count)
        """
        try:
            if not self.youtube_client:
                logger.warning("⚠️ YouTube client not available")
                return []

            logger.debug(f"🎥 Fetching YouTube trending (category: {category_id})")

            request = self.youtube_client.videos().list(
                part="snippet,statistics",
                chart="trendingvideos",
                regionCode="US",
                maxResults=min(count, 50),
                videoCategoryId=category_id
            )

            response = request.execute()
            videos = []

            for item in response.get("items", []):
                title = item["snippet"]["title"]
                views = int(item["statistics"].get("viewCount", 0))
                videos.append((title, views))

            logger.info(f"✅ Retrieved {len(videos)} YouTube trending videos")
            return videos

        except HttpError as e:
            logger.warning(f"⚠️ YouTube API error: {e}")
            return []
        except Exception as e:
            logger.error(f"❌ YouTube trending error: {e}")
            return []

    def _get_cached_trends(self, category: str) -> Optional[List]:
        """
        Get cached trends from database.

        Args:
            category: Topic category

        Returns:
            Cached trends or None if expired
        """
        try:
            cached = self.db_manager.get_cached_trends(category)
            
            if cached:
                # Check if cache is fresh (less than 6 hours old)
                cached_time = datetime.fromisoformat(cached[2])
                age = datetime.now() - cached_time
                
                if age < timedelta(hours=6):
                    logger.debug(f"✅ Using cached trends (age: {age})")
                    # Parse cached trends (stored as JSON string)
                    import json
                    return json.loads(cached[1])
                else:
                    logger.debug("⚠️ Cache expired")

            return None

        except Exception as e:
            logger.warning(f"⚠️ Error retrieving cache: {e}")
            return None

    def _cache_trends(self, category: str, trends: List) -> None:
        """
        Cache trends in database.

        Args:
            category: Topic category
            trends: Trends to cache
        """
        try:
            import json
            trends_json = json.dumps(trends)

            self.db_manager.save_trend_cache(
                category=category,
                trends=trends_json,
                cached_at=datetime.now().isoformat()
            )

            logger.debug(f"✅ Cached {len(trends)} trends for {category}")

        except Exception as e:
            logger.warning(f"⚠️ Error caching trends: {e}")

    def refresh_trends(self) -> None:
        """Refresh all cached trends."""
        try:
            logger.info("🔄 Refreshing all trends")

            categories = [
                "general",
                "technology",
                "health",
                "finance",
                "motivational",
                "personal_development"
            ]

            for category in categories:
                # Force refresh by passing use_cache=False
                self.get_trending_topics(category, use_cache=False)
                logger.debug(f"✅ Refreshed {category}")

            logger.info("✅ All trends refreshed")

        except Exception as e:
            logger.error(f"❌ Error refreshing trends: {e}")