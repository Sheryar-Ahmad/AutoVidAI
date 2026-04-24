"""
AutoVidAI History Screen: Browse, search, and manage all generated videos.
"""

import os
from typing import List
import customtkinter as ctk
from loguru import logger
from database.db_manager import get_all_videos

PAGE_SIZE = 20

class HistoryScreen(ctk.CTkFrame):
    """Video history list with search and actions."""

    def __init__(self, master, *args, **kwargs):
        super().__init__(master, *args, **kwargs)
        self.master = master
        self.all_videos = []
        self.displayed_videos = []
        self._init_ui()
        self._load_videos()

    def _init_ui(self):
        self.pack(fill="both", expand=True)

        top = ctk.CTkFrame(self)
        top.pack(side="top", fill="x", pady=6, padx=10)

        ctk.CTkLabel(top, text="My Videos", font=("Arial", 20, "bold"),
                    text_color="#FFFFFF").pack(side="left", padx=10)

        self.search_var = ctk.StringVar()
        search_entry = ctk.CTkEntry(top, textvariable=self.search_var, width=250,
                                     placeholder_text="Search by title...")
        search_entry.pack(side="left", padx=10)
        search_entry.bind("<KeyRelease>", lambda e: self._filter_videos())

        refresh_btn = ctk.CTkButton(top, text="Refresh", width=80, command=self._load_videos)
        refresh_btn.pack(side="right", padx=5)

        self.video_frame = ctk.CTkScrollableFrame(self, fg_color="#1E1E2E")
        self.video_frame.pack(fill="both", expand=True, padx=10, pady=10)

    def _load_videos(self):
        """Load videos from database."""
        try:
            self.all_videos = get_all_videos()
            self._display_videos()
        except Exception as e:
            logger.error(f"Failed to load videos: {e}")
            self._show_empty("Error loading videos")

    def _filter_videos(self):
        """Filter videos by search query."""
        query = self.search_var.get().strip().lower()
        if not query:
            self.displayed_videos = self.all_videos
        else:
            self.displayed_videos = [
                v for v in self.all_videos
                if query in (v["topic"] or "").lower()
            ]
        self._display_videos()

    def _display_videos(self):
        """Display video list in UI."""
        for widget in self.video_frame.winfo_children():
            widget.destroy()

        videos = self.displayed_videos if hasattr(self, 'displayed_videos') and self.displayed_videos else self.all_videos
        
        if not videos:
            self._show_empty("No videos yet. Create your first video!")
            return

        for video in videos[:PAGE_SIZE]:
            self._create_video_row(video)

        if len(videos) > PAGE_SIZE:
            ctk.CTkLabel(self.video_frame,
                        text=f"Showing {PAGE_SIZE} of {len(videos)} videos",
                        font=("Arial", 10), text_color="#888888").pack(pady=5)

    def _create_video_row(self, video):
        """Create a single video row."""
        row = ctk.CTkFrame(self.video_frame, fg_color="#2A2A3E", corner_radius=8)
        row.pack(fill="x", pady=3, padx=5)

        info_frame = ctk.CTkFrame(row, fg_color="transparent")
        info_frame.pack(side="left", fill="x", expand=True, padx=15, pady=10)

        topic = video["topic"] if video["topic"] else "Unknown"
        ctk.CTkLabel(info_frame, text=str(topic)[:50],
                    font=("Arial", 14, "bold"), text_color="#FFFFFF",
                    anchor="w").pack(anchor="w")

        status = video["status"] if video["status"] else "draft"
        status_color = "#00D084" if status == "uploaded" else "#FFB800"
        ctk.CTkLabel(info_frame, text=f"Status: {status}",
                    font=("Arial", 11), text_color=status_color,
                    anchor="w").pack(anchor="w")

        created = video["created_at"] if video["created_at"] else "Unknown"
        ctk.CTkLabel(info_frame, text=f"Created: {str(created)[:19]}",
                    font=("Arial", 10), text_color="#888888",
                    anchor="w").pack(anchor="w")

        video_type = video["video_type"] if video["video_type"] else "Unknown"
        ctk.CTkLabel(info_frame, text=f"Type: {video_type} | Length: {video['length_minutes'] or '?'} min",
                    font=("Arial", 10), text_color="#888888",
                    anchor="w").pack(anchor="w")

        btn_frame = ctk.CTkFrame(row, fg_color="transparent")
        btn_frame.pack(side="right", padx=10)

        file_path = video["file_path"]
        if file_path and os.path.exists(str(file_path)):
            ctk.CTkButton(btn_frame, text="Preview", width=60,
                         command=lambda p=file_path: os.startfile(os.path.abspath(str(p)))
                         ).pack(side="left", padx=3)

        video_id = video["id"]
        ctk.CTkButton(btn_frame, text="Delete", width=60, fg_color="#CC0000",
                     hover_color="#990000",
                     command=lambda vid=video: self._delete_video(vid)
                     ).pack(side="left", padx=3)

    def _show_empty(self, message: str):
        """Show empty state message."""
        for widget in self.video_frame.winfo_children():
            widget.destroy()
        ctk.CTkLabel(self.video_frame, text=message,
                    font=("Arial", 16), text_color="#888888").pack(pady=60)

    def _delete_video(self, video):
        """Delete video from database and disk."""
        try:
            file_path = video["file_path"]
            video_id = video["id"]

            if file_path and os.path.exists(str(file_path)):
                os.remove(str(file_path))
                logger.info(f"Deleted file: {file_path}")

            from database.db_manager import get_connection
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute("DELETE FROM videos WHERE id=?", (video_id,))
            conn.commit()
            conn.close()

            logger.info(f"Deleted video ID: {video_id}")
            self._load_videos()

        except Exception as e:
            logger.error(f"Delete failed: {e}")