"""
AutoVidAI - Dashboard Screen

Shows:
- Total videos created & uploaded
- Recent activity log
- API status indicators (FREE APIs only)
- Trending topics
- Create Video button
"""

from typing import Optional
import customtkinter as ctk
from loguru import logger
from datetime import datetime

from database.db_manager import get_all_videos, get_total_videos, get_total_uploaded, get_trend_cache
from modules.settings_manager import get_api_key, get_all_api_keys


class DashboardScreen(ctk.CTkFrame):
    """Dashboard screen for application home."""

    COLORS = {
        "bg_dark": "#1E1E2E",
        "card_bg": "#2A2A3E",
        "accent": "#2E75B6",
        "text": "#FFFFFF",
        "text_secondary": "#CCCCCC",
        "success": "#00D084",
        "error": "#FF4444",
        "warning": "#FFB800"
    }

    def __init__(self, parent: ctk.CTkFrame) -> None:
        """Initialize dashboard screen."""
        super().__init__(parent, fg_color=self.COLORS["bg_dark"])
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)
        logger.info("Loading Dashboard")
        self._create_dashboard()

    def _create_dashboard(self) -> None:
        """Create dashboard layout."""
        try:
            scroll_frame = ctk.CTkScrollableFrame(
                self, fg_color=self.COLORS["bg_dark"],
                scrollbar_button_color=self.COLORS["accent"]
            )
            scroll_frame.grid(row=0, column=0, sticky="nsew", padx=20, pady=20)
            scroll_frame.grid_columnconfigure(0, weight=1)
            self._create_header(scroll_frame)
            self._create_stats_section(scroll_frame)
            self._create_api_status_section(scroll_frame)
            self._create_trending_section(scroll_frame)
            self._create_activity_section(scroll_frame)
            self._create_action_buttons(scroll_frame)
            logger.info("Dashboard created successfully")
        except Exception as e:
            logger.error(f"Error creating dashboard: {e}")
            raise

    def _create_header(self, parent: ctk.CTkScrollableFrame) -> None:
        """Create header section."""
        header_frame = ctk.CTkFrame(parent, fg_color="transparent")
        header_frame.grid(row=0, column=0, sticky="ew", pady=(0, 30))
        header_frame.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(header_frame, text="Dashboard", text_color=self.COLORS["text"],
                     font=("Arial", 28, "bold")).grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(header_frame, text=f"Welcome back! {datetime.now().strftime('%A, %B %d, %Y')}",
                     text_color=self.COLORS["text_secondary"],
                     font=("Arial", 12)).grid(row=1, column=0, sticky="w", pady=(5, 0))

    def _create_stats_section(self, parent: ctk.CTkScrollableFrame) -> None:
        """Create statistics cards section."""
        stats_frame = ctk.CTkFrame(parent, fg_color="transparent")
        stats_frame.grid(row=1, column=0, sticky="ew", pady=(0, 30))
        stats_frame.grid_columnconfigure((0, 1, 2), weight=1)
        try:
            total_videos = get_total_videos()
            uploaded_videos = get_total_uploaded()
        except Exception as e:
            logger.warning(f"Error fetching video stats: {e}")
            total_videos = 0
            uploaded_videos = 0
        self._create_stat_card(stats_frame, 0, 0, "Total Videos", str(total_videos), "Created")
        self._create_stat_card(stats_frame, 0, 1, "Uploaded", str(uploaded_videos), "Published")
        self._create_stat_card(stats_frame, 0, 2, "This Month", "0", "Videos")

    def _create_stat_card(self, parent, row, col, title, value, subtitle) -> None:
        """Create a single stat card."""
        card = ctk.CTkFrame(parent, fg_color=self.COLORS["card_bg"],
                            corner_radius=10, border_width=1, border_color=self.COLORS["accent"])
        card.grid(row=row, column=col, sticky="nsew", padx=10, pady=10)
        card.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(card, text=title, text_color=self.COLORS["text_secondary"],
                     font=("Arial", 11)).grid(row=0, column=0, padx=20, pady=(15, 0))
        ctk.CTkLabel(card, text=value, text_color=self.COLORS["accent"],
                     font=("Arial", 28, "bold")).grid(row=1, column=0, padx=20, pady=5)
        ctk.CTkLabel(card, text=subtitle, text_color=self.COLORS["text_secondary"],
                     font=("Arial", 10)).grid(row=2, column=0, padx=20, pady=(0, 15))

    def _create_api_status_section(self, parent: ctk.CTkScrollableFrame) -> None:
        """Create API status indicators - FREE APIs only."""
        status_frame = ctk.CTkFrame(parent, fg_color="transparent")
        status_frame.grid(row=2, column=0, sticky="ew", pady=(0, 30))
        status_frame.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(status_frame, text="API Status", text_color=self.COLORS["text"],
                     font=("Arial", 14, "bold")).grid(row=0, column=0, sticky="w", pady=(0, 15))

        apis = [
            ("Pexels Videos", "pexels_api_key"),
            ("Pixabay Videos", "pixabay_api_key"),
            ("Wikipedia", "wikipedia_ready"),
            ("Edge TTS Voice", "edge_tts_ready"),
            ("YouTube Intel", "youtube_intel_ready"),
            ("ML Brain (10K)", "ml_brain_ready")
        ]

        for i, (api_name, api_key_name) in enumerate(apis):
            if api_key_name in ["wikipedia_ready", "edge_tts_ready", "youtube_intel_ready", "ml_brain_ready"]:
                has_key = True
            else:
                try:
                    key = get_api_key(api_key_name)
                    has_key = key is not None and len(key) > 0
                except:
                    has_key = False
            status = "Active" if has_key else "Set Up"
            color = self.COLORS["success"] if has_key else self.COLORS["warning"]

            item = ctk.CTkFrame(status_frame, fg_color=self.COLORS["card_bg"], corner_radius=8)
            item.grid(row=i + 1, column=0, sticky="ew", pady=5)
            item.grid_columnconfigure(0, weight=1)
            ctk.CTkLabel(item, text=api_name, text_color=self.COLORS["text"],
                        font=("Arial", 12)).grid(row=0, column=0, sticky="w", padx=15, pady=10)
            ctk.CTkLabel(item, text=status, text_color=color,
                        font=("Arial", 11, "bold")).grid(row=0, column=1, sticky="e", padx=15, pady=10)

    def _create_trending_section(self, parent: ctk.CTkScrollableFrame) -> None:
        """Create trending topics section."""
        trending_frame = ctk.CTkFrame(parent, fg_color="transparent")
        trending_frame.grid(row=3, column=0, sticky="ew", pady=(0, 30))
        trending_frame.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(trending_frame, text="Trending Topics", text_color=self.COLORS["text"],
                     font=("Arial", 14, "bold")).grid(row=0, column=0, sticky="w", pady=(0, 15))

        try:
            trending_json = get_trend_cache("general")
            if trending_json:
                import json
                trending = json.loads(trending_json)
            else:
                trending = [{"topic": "Connect to internet to load trends", "popularity": 0}]
        except Exception:
            trending = [{"topic": "No trends available", "popularity": 0}]

        for i, trend in enumerate(trending[:5]):
            card = ctk.CTkFrame(trending_frame, fg_color=self.COLORS["card_bg"], corner_radius=8)
            card.grid(row=i + 1, column=0, sticky="ew", pady=5)
            card.grid_columnconfigure(0, weight=1)
            topic_name = trend.get("topic", trend) if isinstance(trend, dict) else str(trend)
            ctk.CTkLabel(card, text=f"{topic_name}", text_color=self.COLORS["text"],
                        font=("Arial", 11)).grid(row=0, column=0, sticky="w", padx=15, pady=8)

    def _create_activity_section(self, parent: ctk.CTkScrollableFrame) -> None:
        """Create recent activity section."""
        activity_frame = ctk.CTkFrame(parent, fg_color="transparent")
        activity_frame.grid(row=4, column=0, sticky="ew", pady=(0, 30))
        activity_frame.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(activity_frame, text="Recent Activity", text_color=self.COLORS["text"],
                     font=("Arial", 14, "bold")).grid(row=0, column=0, sticky="w", pady=(0, 15))

        try:
            videos = get_all_videos()
            recent = videos[-5:] if videos else []
        except Exception:
            recent = []

        if not recent:
            ctk.CTkLabel(activity_frame, text="No activity yet. Create your first video!",
                        text_color=self.COLORS["text_secondary"],
                        font=("Arial", 11)).grid(row=1, column=0, sticky="ew", pady=20)
        else:
            for i, video in enumerate(reversed(recent)):
                item = ctk.CTkFrame(activity_frame, fg_color=self.COLORS["card_bg"], corner_radius=8)
                item.grid(row=i + 1, column=0, sticky="ew", pady=5)
                item.grid_columnconfigure(0, weight=1)
                topic = video["topic"] if hasattr(video, "keys") else video[1]
                status_text = "Uploaded" if video["status"] == "uploaded" else "Draft"
                color = self.COLORS["success"] if status_text == "Uploaded" else self.COLORS["warning"]
                ctk.CTkLabel(item, text=f"{topic[:40]}", text_color=self.COLORS["text"],
                            font=("Arial", 11)).grid(row=0, column=0, sticky="w", padx=15, pady=8)
                ctk.CTkLabel(item, text=status_text, text_color=color,
                            font=("Arial", 10)).grid(row=0, column=1, sticky="e", padx=15, pady=8)

    def _create_action_buttons(self, parent: ctk.CTkScrollableFrame) -> None:
        """Create action buttons."""
        button_frame = ctk.CTkFrame(parent, fg_color="transparent")
        button_frame.grid(row=5, column=0, sticky="ew", pady=20)
        create_btn = ctk.CTkButton(
            button_frame,
            text="CREATE NEW VIDEO",
            font=("Arial", 14, "bold"),
            fg_color=self.COLORS["accent"],
            hover_color="#3A8FD6",
            height=50,
            corner_radius=8,
            command=self._on_create_video
        )
        create_btn.pack(fill="x")

    def _on_create_video(self) -> None:
        """Handle create video button click - navigate to video creator."""
        logger.info("Create video button clicked")
        # Navigate up to find MainWindow
        parent = self.master
        while parent:
            if hasattr(parent, 'show_video_creator'):
                parent.show_video_creator()
                return
            parent = getattr(parent, 'master', None)