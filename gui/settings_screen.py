"""
AutoVidAI - Settings Screen (FREE with Cloudflare Workers AI)
"""

from typing import Dict
import customtkinter as ctk
from loguru import logger
import threading
import tkinter.filedialog as filedialog
import tkinter.messagebox as messagebox

from modules.settings_manager import save_api_key, get_api_key, save_preference, get_all_api_keys


class SettingsScreen(ctk.CTkFrame):
    """Settings screen for API keys and preferences."""

    COLORS = {
        "bg_dark": "#1E1E2E", "card_bg": "#2A2A3E", "accent": "#2E75B6",
        "text": "#FFFFFF", "text_secondary": "#CCCCCC",
        "success": "#00D084", "error": "#FF4444",
    }

    def __init__(self, parent, *args, **kwargs):
        super().__init__(parent, fg_color=self.COLORS["bg_dark"])
        self.api_inputs: Dict[str, ctk.CTkEntry] = {}
        self.test_labels: Dict[str, ctk.CTkLabel] = {}
        self.pref_widgets: Dict[str, any] = {}
        self._create_settings()

    def _create_settings(self):
        scroll = ctk.CTkScrollableFrame(self, fg_color=self.COLORS["bg_dark"],
                                         scrollbar_button_color=self.COLORS["accent"])
        scroll.pack(fill="both", expand=True, padx=20, pady=20)

        ctk.CTkLabel(scroll, text="Settings", font=("Arial", 24, "bold"),
                    text_color=self.COLORS["text"]).pack(pady=(0, 20))

        # API Keys Section
        ctk.CTkLabel(scroll, text="API Keys", font=("Arial", 16, "bold"),
                    text_color=self.COLORS["accent"]).pack(anchor="w", pady=(10, 10))

        ctk.CTkLabel(scroll, text="Get free keys at:", font=("Arial", 10),
                    text_color=self.COLORS["text_secondary"]).pack(anchor="w")
        ctk.CTkLabel(scroll, text="dash.cloudflare.com | pexels.com/api | pixabay.com/api/docs",
                    font=("Arial", 10), text_color=self.COLORS["accent"]).pack(anchor="w", pady=(0, 10))

        apis = [
            ("Cloudflare Account ID", "cloudflare_account_id", "dash.cloudflare.com - 100K FREE AI/day"),
            ("Cloudflare API Token", "cloudflare_api_token", "dash.cloudflare.com - Workers AI"),
            ("Pexels API Key", "pexels_api_key", "pexels.com/api - Free stock videos"),
            ("Pixabay API Key", "pixabay_api_key", "pixabay.com/api/docs - Free videos & music"),
        ]

        for label, key, hint in apis:
            self._create_api_row(scroll, label, key, hint)

        # Preferences
        ctk.CTkLabel(scroll, text="Preferences", font=("Arial", 16, "bold"),
                    text_color=self.COLORS["accent"]).pack(anchor="w", pady=(20, 10))

        self._create_pref_row(scroll, "Default Video Length (min)", "default_video_length",
                              ["2", "3", "5", "8", "10"], "5")
        self._create_pref_row(scroll, "Default Voice", "default_voice",
                              ["Marcus", "Sarah", "James", "Emma"], "Marcus")
        self._create_pref_row(scroll, "Video Style", "default_style",
                              ["Documentary", "Motivational", "Educational", "News"], "Documentary")
        self._create_toggle_row(scroll, "Add Subtitles", "add_subtitles", True)
        self._create_folder_row(scroll)

        # Free services status
        ctk.CTkLabel(scroll, text="Always Free Services", font=("Arial", 16, "bold"),
                    text_color=self.COLORS["accent"]).pack(anchor="w", pady=(20, 10))

        free_services = [
            ("Cloudflare AI (Llama 3)", "100K requests/day FREE"),
            ("Wikipedia Research", "100% Free"),
            ("Edge TTS Voiceover", "100% Free - Unlimited"),
            ("YouTube Intelligence", "100% Free"),
            ("ML Brain (10K trained)", "100% Free"),
            ("FFmpeg Video Editor", "100% Free"),
            ("Pexels + Pixabay + Coverr + Mixkit", "100% Free"),
        ]
        for name, status in free_services:
            frame = ctk.CTkFrame(scroll, fg_color=self.COLORS["card_bg"], corner_radius=8)
            frame.pack(fill="x", pady=3)
            ctk.CTkLabel(frame, text=name, font=("Arial", 11),
                        text_color=self.COLORS["text"]).pack(side="left", padx=15, pady=8)
            ctk.CTkLabel(frame, text=status, font=("Arial", 11),
                        text_color=self.COLORS["success"]).pack(side="right", padx=15, pady=8)

        # Save button
        ctk.CTkButton(scroll, text="SAVE ALL SETTINGS", font=("Arial", 14, "bold"),
                     fg_color=self.COLORS["accent"], hover_color="#3A8FD6",
                     height=45, corner_radius=8,
                     command=self._save_all).pack(pady=30, fill="x")

    def _create_api_row(self, parent, label, key, hint=""):
        frame = ctk.CTkFrame(parent, fg_color=self.COLORS["card_bg"], corner_radius=8)
        frame.pack(fill="x", pady=5)
        top = ctk.CTkFrame(frame, fg_color="transparent")
        top.pack(fill="x", padx=15, pady=(10, 0))
        ctk.CTkLabel(top, text=label, font=("Arial", 11),
                    text_color=self.COLORS["text"]).pack(side="left")
        ctk.CTkLabel(top, text=hint, font=("Arial", 9),
                    text_color=self.COLORS["text_secondary"]).pack(side="right")

        bottom = ctk.CTkFrame(frame, fg_color="transparent")
        bottom.pack(fill="x", padx=15, pady=(5, 10))
        entry = ctk.CTkEntry(bottom, width=300, show="*", placeholder_text="Enter key...")
        entry.pack(side="left", fill="x", expand=True)
        try:
            existing = get_api_key(key)
            if existing:
                entry.insert(0, existing)
        except:
            pass
        self.api_inputs[key] = entry
        test_btn = ctk.CTkButton(bottom, text="Test", width=60, font=("Arial", 10),
                                  command=lambda k=key, e=entry: self._test_key(k, e))
        test_btn.pack(side="right", padx=(10, 0))
        status = ctk.CTkLabel(frame, text="", font=("Arial", 9))
        status.pack(anchor="w", padx=15, pady=(0, 5))
        self.test_labels[key] = status

    def _test_key(self, key, entry):
        def worker():
            try:
                value = entry.get().strip()
                if not value:
                    self._set_status(key, "Empty", self.COLORS["error"])
                    return
                if key == "cloudflare_api_token":
                    # Test Cloudflare API
                    try:
                        account_id = self.api_inputs.get("cloudflare_account_id")
                        acct = account_id.get().strip() if account_id else ""
                        import requests
                        resp = requests.post(
                            f"https://api.cloudflare.com/client/v4/accounts/{acct}/ai/run/@cf/meta/llama-3-8b-instruct",
                            headers={"Authorization": f"Bearer {value}"},
                            json={"messages": [{"role": "user", "content": "Hi"}], "max_tokens": 5},
                            timeout=10
                        )
                        if resp.status_code == 200:
                            self._set_status(key, "Valid - Connected!", self.COLORS["success"])
                        elif resp.status_code == 401:
                            self._set_status(key, "Invalid token", self.COLORS["error"])
                        else:
                            self._set_status(key, f"Error: {resp.status_code}", self.COLORS["error"])
                    except:
                        self._set_status(key, "Connection failed", self.COLORS["error"])
                elif len(value) > 5:
                    self._set_status(key, "Valid format - Save to use", self.COLORS["success"])
                else:
                    self._set_status(key, "Too short", self.COLORS["error"])
            except Exception as e:
                self._set_status(key, f"Error", self.COLORS["error"])
        threading.Thread(target=worker, daemon=True).start()

    def _set_status(self, key, message, color):
        if key in self.test_labels:
            self.test_labels[key].configure(text=message, text_color=color)

    def _create_pref_row(self, parent, label, key, options, default):
        frame = ctk.CTkFrame(parent, fg_color=self.COLORS["card_bg"], corner_radius=8)
        frame.pack(fill="x", pady=5)
        ctk.CTkLabel(frame, text=label, font=("Arial", 11),
                    text_color=self.COLORS["text"]).pack(side="left", padx=15, pady=10)
        dropdown = ctk.CTkOptionMenu(frame, values=options, fg_color=self.COLORS["accent"],
                                      button_color=self.COLORS["accent"])
        dropdown.set(default)
        dropdown.pack(side="right", padx=15, pady=10)
        self.pref_widgets[key] = dropdown

    def _create_toggle_row(self, parent, label, key, default):
        frame = ctk.CTkFrame(parent, fg_color=self.COLORS["card_bg"], corner_radius=8)
        frame.pack(fill="x", pady=5)
        ctk.CTkLabel(frame, text=label, font=("Arial", 11),
                    text_color=self.COLORS["text"]).pack(side="left", padx=15, pady=10)
        toggle = ctk.CTkSwitch(frame, text="")
        if default:
            toggle.select()
        toggle.pack(side="right", padx=15, pady=10)
        self.pref_widgets[key] = toggle

    def _create_folder_row(self, parent):
        frame = ctk.CTkFrame(parent, fg_color=self.COLORS["card_bg"], corner_radius=8)
        frame.pack(fill="x", pady=5)
        ctk.CTkLabel(frame, text="Output Folder", font=("Arial", 11),
                    text_color=self.COLORS["text"]).pack(side="left", padx=15, pady=10)
        self.folder_label = ctk.CTkLabel(frame, text="./output", font=("Arial", 10),
                                          text_color=self.COLORS["text_secondary"])
        self.folder_label.pack(side="left", padx=5)
        ctk.CTkButton(frame, text="Browse", width=70, font=("Arial", 10),
                     command=self._browse_folder).pack(side="right", padx=15, pady=10)

    def _browse_folder(self):
        folder = filedialog.askdirectory(title="Select Output Folder")
        if folder:
            self.folder_label.configure(text=folder)

    def _save_all(self):
        try:
            for key, entry in self.api_inputs.items():
                value = entry.get().strip()
                if value:
                    save_api_key(key, value)
            for key, widget in self.pref_widgets.items():
                if hasattr(widget, 'get'):
                    save_preference(key, str(widget.get()))
            logger.info("All settings saved")
            messagebox.showinfo("Success", "Settings saved!")
        except Exception as e:
            logger.error(f"Save failed: {e}")
            messagebox.showerror("Error", f"Failed: {e}")