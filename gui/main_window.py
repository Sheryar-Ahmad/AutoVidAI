"""
AutoVidAI Main Window

Main application window with sidebar navigation and screen management.
"""

import customtkinter as ctk
from loguru import logger


class MainWindow(ctk.CTk):
    """Main application window with navigation and screen management."""

    COLORS = {
        "bg_dark": "#1E1E2E",
        "sidebar": "#1A3A6B",
        "accent": "#2E75B6",
        "text": "#FFFFFF",
        "text_secondary": "#CCCCCC",
        "button_hover": "#3A8FD6"
    }

    def __init__(self, settings=None):
        """
        Initialize main window.
        
        Args:
            settings: Settings dictionary or None
        """
        super().__init__()
        
        self.settings = settings or {}
        
        # Window setup
        self.title("AutoVidAI - Automated Video Creator")
        self.geometry("1280x780")
        self.minsize(1024, 680)
        
        # Configure grid
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)
        
        logger.info("MainWindow initializing...")
        
        # Create sidebar
        self._create_sidebar()
        
        # Create main content area
        self.content_frame = ctk.CTkFrame(self, fg_color=self.COLORS["bg_dark"])
        self.content_frame.grid(row=0, column=1, sticky="nsew")
        
        # Current screen
        self.current_screen = None
        
        # Show dashboard by default
        self.show_dashboard()
        
        logger.info("MainWindow initialized successfully")
    
    def _create_sidebar(self):
        """Create navigation sidebar."""
        sidebar = ctk.CTkFrame(
            self,
            fg_color=self.COLORS["sidebar"],
            width=220,
            corner_radius=0
        )
        sidebar.grid(row=0, column=0, sticky="nsw")
        sidebar.grid_rowconfigure(7, weight=1)
        
        # App logo/title
        logo = ctk.CTkLabel(
            sidebar,
            text="AutoVidAI",
            font=("Arial", 20, "bold"),
            text_color=self.COLORS["text"]
        )
        logo.grid(row=0, column=0, padx=20, pady=(30, 30))
        
        # Navigation buttons
        nav_buttons = [
            ("Dashboard", self.show_dashboard),
            ("Create Video", self.show_video_creator),
            ("My Videos", self.show_history),
            ("Settings", self.show_settings),
        ]
        
        for i, (text, command) in enumerate(nav_buttons):
            btn = ctk.CTkButton(
                sidebar,
                text=text,
                font=("Arial", 13),
                fg_color="transparent",
                hover_color=self.COLORS["button_hover"],
                anchor="w",
                height=45,
                corner_radius=8,
                command=command
            )
            btn.grid(row=i + 1, column=0, padx=15, pady=5, sticky="ew")
        
        # Status bar at bottom
        self.status_label = ctk.CTkLabel(
            sidebar,
            text="Ready",
            font=("Arial", 10),
            text_color=self.COLORS["text_secondary"]
        )
        self.status_label.grid(row=8, column=0, padx=20, pady=20)
    
    def _clear_content(self):
        """Clear the main content area."""
        for widget in self.content_frame.winfo_children():
            widget.destroy()
    
    def show_dashboard(self):
        """Show dashboard screen."""
        self._clear_content()
        self.status_label.configure(text="Dashboard")
        
        try:
            from gui.dashboard import DashboardScreen
            dashboard = DashboardScreen(self.content_frame)
            dashboard.pack(fill="both", expand=True)
            self.current_screen = dashboard
            logger.info("Dashboard loaded")
        except Exception as e:
            logger.error(f"Failed to load dashboard: {e}")
            self._show_error(f"Dashboard Error: {e}")
    
    def show_video_creator(self):
        """Show video creation wizard."""
        self._clear_content()
        self.status_label.configure(text="Video Creator")
        
        try:
            from gui.video_creator import VideoCreatorWizard
            creator = VideoCreatorWizard(self.content_frame)
            creator.pack(fill="both", expand=True)
            self.current_screen = creator
            logger.info("Video creator loaded")
        except Exception as e:
            logger.error(f"Failed to load video creator: {e}")
            self._show_error(f"Video Creator Error: {e}")
    
    def show_history(self):
        """Show video history screen."""
        self._clear_content()
        self.status_label.configure(text="My Videos")
        
        try:
            from gui.history_screen import HistoryScreen
            history = HistoryScreen(self.content_frame)
            history.pack(fill="both", expand=True)
            self.current_screen = history
            logger.info("History loaded")
        except Exception as e:
            logger.error(f"Failed to load history: {e}")
            self._show_error(f"History Error: {e}")
    
    def show_settings(self):
        """Show settings screen."""
        self._clear_content()
        self.status_label.configure(text="Settings")
        
        try:
            from gui.settings_screen import SettingsScreen
            settings_screen = SettingsScreen(self.content_frame)
            settings_screen.pack(fill="both", expand=True)
            self.current_screen = settings_screen
            logger.info("Settings loaded")
        except Exception as e:
            logger.error(f"Failed to load settings: {e}")
            self._show_error(f"Settings Error: {e}")
    
    def _show_error(self, message: str):
        """Show error message in content area."""
        error_label = ctk.CTkLabel(
            self.content_frame,
            text=f"ERROR: {message}",
            font=("Arial", 14),
            text_color="#FF4444",
            wraplength=600
        )
        error_label.pack(pady=50)