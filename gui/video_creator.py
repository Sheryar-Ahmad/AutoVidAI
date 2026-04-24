"""
AutoVidAI Video Creation Wizard — PROFESSIONAL v10.0
=====================================================
All modules integrated with enterprise‑grade error handling,
intelligent music selection, script‑based clip matching, and
real‑time AI analytics.
"""

import os
import threading
import queue
import time
from typing import Optional, Dict, Any
from pathlib import Path
import customtkinter as ctk
from loguru import logger

from modules.youtube_intelligence import AdvancedYouTubeIntelligence
from modules.ml_master import AutoVidAI_Brain

# ----------------------------------------------------------------------
# Constants
# ----------------------------------------------------------------------
MIN_VIDEO_LENGTH = 2
MAX_VIDEO_LENGTH = 10

DEFAULT_TOPICS = [
    "The History of Ancient Rome", "How AI is Changing the World",
    "Top 10 Space Discoveries", "Motivation: Never Give Up",
    "The Future of Technology", "Wildlife of the Amazon",
    "World's Most Amazing Places", "Success Habits of Billionaires",
    "Mysteries of the Ocean", "The Science of Happiness"
]

VOICES      = ["Marcus (American Male)", "Sarah (American Female)", "James (British Male)", "Emma (British Female)"]
VOICE_IDS   = ["V001", "V003", "V002", "V004"]
STYLES      = ["Documentary", "Motivational", "Educational", "News‑Style"]
MUSIC_OPTIONS = ["None", "Auto (AI Picks)", "Cinematic", "Upbeat", "Calm", "Inspirational"]


# ----------------------------------------------------------------------
# Helper functions (in‑file to avoid cross‑module issues)
# ----------------------------------------------------------------------
def _extract_keywords_from_script(script: str, topic: str, max_kw: int = 8) -> list:
    """Extract meaningful keywords from the script for better clip matching."""
    words = script.lower().split()
    stopwords = {
        'the','a','an','is','are','was','were','be','been','being',
        'have','has','had','do','does','did','will','would','shall','should',
        'may','might','must','can','could','i','you','he','she','it','we','they',
        'me','him','her','us','them','my','your','his','its','our','their',
        'this','that','these','those','am','no','not','nor','too','very',
        'just','about','and','but','or','if','because','as','until','while',
        'of','at','by','for','with','about','between','into','through','during',
        'before','after','above','below','to','from','in','out','on','off','over','under',
        'again','further','then','once','here','there','when','where','why','how',
        'all','both','each','few','more','most','other','some','such','only','own','same','so'
    }
    meaningful = []
    for w in words:
        clean = w.strip('.,!?:;()"\'')
        if len(clean) > 4 and clean.isalpha() and clean not in stopwords:
            meaningful.append(clean)
    unique = list(dict.fromkeys(meaningful))
    keywords = [topic] + unique[:max_kw - 1]
    return keywords if keywords else [topic, "documentary", "nature"]


# ----------------------------------------------------------------------
# Main Wizard Class
# ----------------------------------------------------------------------
class VideoCreatorWizard(ctk.CTkFrame):
    """5‑step wizard with professional pipeline."""

    def __init__(self, master, *args, **kwargs):
        super().__init__(master, *args, **kwargs)
        self.master = master
        self.state: Dict[str, Any] = {}
        self.step = 1
        self.steps_total = 5
        self.status_msg  = ctk.StringVar(value="Start creating your video!")
        self.progress_val = ctk.IntVar(value=0)
        self._init_ui()
        self.worker_thread: Optional[threading.Thread] = None
        self.worker_queue  = queue.Queue()
        self.cancel_flag   = threading.Event()
        self.ai_brain      = AutoVidAI_Brain()
        self.yt_intel      = AdvancedYouTubeIntelligence()

    # ---- UI Setup ----------------------------------------------------------
    def _init_ui(self):
        self.pack(fill="both", expand=True)
        ctk.CTkLabel(self, text="Video Creator Wizard", font=("Arial", 24, "bold")).pack(pady=15)
        self.progress_label = ctk.CTkLabel(self, text=self._step_text(), font=("Arial", 14))
        self.progress_label.pack(pady=5)
        self.status_label = ctk.CTkLabel(self, textvariable=self.status_msg,
                                         wraplength=600, font=("Arial", 12))
        self.status_label.pack(pady=5)
        self.progress_bar = ctk.CTkProgressBar(self, width=400, height=15)
        self.progress_bar.pack(pady=10)
        self.progress_bar.set(0)
        self.content_frame = ctk.CTkFrame(self)
        self.content_frame.pack(fill="both", expand=True, padx=30, pady=10)
        nav_frame = ctk.CTkFrame(self)
        nav_frame.pack(pady=10, fill="x")
        self.back_btn = ctk.CTkButton(nav_frame, text="Back", command=self._on_back, width=100)
        self.back_btn.pack(side='left', padx=10)
        self.next_btn = ctk.CTkButton(nav_frame, text="Next", command=self._on_next, width=100)
        self.next_btn.pack(side='left', padx=10)
        ctk.CTkButton(nav_frame, text="Cancel", command=self._on_cancel,
                      fg_color="#990000", width=100).pack(side='right', padx=10)
        self._draw_step()

    def _step_text(self) -> str:
        return f"Step {self.step} of {self.steps_total}"

    def _clear_content(self):
        for widget in self.content_frame.winfo_children():
            widget.destroy()

    def _draw_step(self):
        self._clear_content()
        self.progress_label.configure(text=self._step_text())
        if self.step == 1:   self._step_topic()
        elif self.step == 2: self._step_settings()
        elif self.step == 3: self._step_voice()
        elif self.step == 4: self._step_review()
        elif self.step == 5: self._step_progress()

    def _on_back(self):
        if self.step > 1:
            self.step -= 1
            self._draw_step()

    def _on_next(self):
        if self.step < 5 and self._validate():
            self.step += 1
            self._draw_step()

    def _on_cancel(self):
        self.cancel_flag.set()
        self.status_msg.set("Cancelled")
        self.step = 1
        self._draw_step()

    # ---- Validation --------------------------------------------------------
    def _validate(self) -> bool:
        if self.step == 1:
            topic = self.topic_var.get().strip() if hasattr(self, 'topic_var') else ""
            if not topic:
                self.status_msg.set("Please select or enter a topic!")
                return False
            self.state["topic"] = topic
            return True
        elif self.step == 2:
            self.state["length"] = int(self.length_slider.get())
            self.state["style"]  = self.style_var.get()
            return True
        elif self.step == 3:
            idx = VOICES.index(self.voice_var.get()) if self.voice_var.get() in VOICES else 0
            self.state["voice"] = VOICE_IDS[idx]
            self.state["music"] = self.music_var.get()
            return True
        return True

    # ---- Step UI Methods ---------------------------------------------------
    def _step_topic(self):
        ctk.CTkLabel(self.content_frame, text="Choose Your Video Topic",
                     font=("Arial", 18, "bold")).pack(pady=10)
        self.topic_var = ctk.StringVar(value=DEFAULT_TOPICS[0])
        ctk.CTkLabel(self.content_frame, text="Select a topic:", font=("Arial", 13)).pack()
        ctk.CTkComboBox(self.content_frame, values=DEFAULT_TOPICS,
                        variable=self.topic_var, width=400).pack(pady=5)
        ctk.CTkLabel(self.content_frame, text="Or type your own:",
                     font=("Arial", 13)).pack(pady=(15, 0))
        self.custom_entry = ctk.CTkEntry(self.content_frame, width=400,
                                         placeholder_text="Enter custom topic...")
        self.custom_entry.pack(pady=5)
        self.custom_entry.bind("<KeyRelease>", lambda e: self.topic_var.set(self.custom_entry.get()))

    def _step_settings(self):
        ctk.CTkLabel(self.content_frame, text="Video Settings",
                     font=("Arial", 18, "bold")).pack(pady=10)
        ctk.CTkLabel(self.content_frame, text="Video Length (minutes):",
                     font=("Arial", 13)).pack()
        self.length_slider = ctk.CTkSlider(self.content_frame, from_=2, to=10,
                                           number_of_steps=8, width=400)
        self.length_slider.set(2)
        self.length_slider.pack(pady=5)
        self.length_label = ctk.CTkLabel(self.content_frame, text="2 minutes",
                                         font=("Arial", 16, "bold"))
        self.length_label.pack()
        self.length_slider.configure(command=lambda v: self.length_label.configure(
            text=f"{int(v)} minutes"))
        ctk.CTkLabel(self.content_frame, text="Video Style:",
                     font=("Arial", 13)).pack(pady=(15, 0))
        self.style_var = ctk.StringVar(value=STYLES[0])
        ctk.CTkComboBox(self.content_frame, values=STYLES,
                        variable=self.style_var, width=400).pack(pady=5)

    def _step_voice(self):
        ctk.CTkLabel(self.content_frame, text="Voice & Music",
                     font=("Arial", 18, "bold")).pack(pady=10)
        ctk.CTkLabel(self.content_frame, text="Select Voice:", font=("Arial", 13)).pack()
        self.voice_var = ctk.StringVar(value=VOICES[0])
        ctk.CTkComboBox(self.content_frame, values=VOICES,
                        variable=self.voice_var, width=400).pack(pady=5)
        ctk.CTkLabel(self.content_frame, text="Background Music:",
                     font=("Arial", 13)).pack(pady=(15, 0))
        self.music_var = ctk.StringVar(value=MUSIC_OPTIONS[0])
        ctk.CTkComboBox(self.content_frame, values=MUSIC_OPTIONS,
                        variable=self.music_var, width=400).pack(pady=5)
        ctk.CTkButton(self.content_frame, text="Preview Voice",
                      command=self._preview_voice).pack(pady=20)

    def _preview_voice(self):
        try:
            from modules.voice_engine import VoiceEngine
            engine = VoiceEngine()
            voice_id = VOICE_IDS[VOICES.index(self.voice_var.get())] if self.voice_var.get() in VOICES else "V001"
            self.status_msg.set("Generating voice preview...")
            preview_path = engine.preview_voice(voice_id)
            if preview_path and os.path.exists(preview_path):
                os.startfile(preview_path)
                self.status_msg.set("Playing voice preview...")
            else:
                self.status_msg.set("Preview failed")
        except Exception as e:
            logger.error(f"Voice preview failed: {e}")

    def _step_review(self):
        ctk.CTkLabel(self.content_frame, text="Review & Confirm",
                     font=("Arial", 18, "bold")).pack(pady=10)
        info = [
            ("Topic", self.state.get("topic", "N/A")),
            ("Length", f"{self.state.get('length', 2)} minutes"),
            ("Style", self.state.get("style", "Documentary")),
            ("Voice", self.state.get("voice", "V001")),
            ("Music", self.state.get("music", "None")),
            ("AI Script", "Cloudflare AI (100% FREE)"),
            ("Estimated Cost", "FREE (100% free services)"),
        ]
        for label, value in info:
            frame = ctk.CTkFrame(self.content_frame, fg_color="#2A2A3E", corner_radius=8)
            frame.pack(fill="x", pady=5, padx=20)
            ctk.CTkLabel(frame, text=f"{label}: {value}", font=("Arial", 13),
                         text_color="#FFFFFF").pack(pady=8, padx=15)
        ctk.CTkButton(self.content_frame, text="START CREATING VIDEO",
                      font=("Arial", 16, "bold"), fg_color="#00D084", hover_color="#00B873",
                      height=50, corner_radius=10,
                      command=self._start_creation).pack(pady=25)

    def _step_progress(self):
        ctk.CTkLabel(self.content_frame, text="Creating Your Video...",
                     font=("Arial", 18, "bold")).pack(pady=10)
        ctk.CTkLabel(self.content_frame, textvariable=self.status_msg,
                     font=("Arial", 12), wraplength=500).pack(pady=10)
        self.progress_bar.pack(pady=10)

    # ---- Pipeline Control --------------------------------------------------
    def _start_creation(self):
        if self.worker_thread and self.worker_thread.is_alive():
            return
        self.step = 5
        self._draw_step()
        self.cancel_flag.clear()
        self.progress_val.set(0)
        self.worker_thread = threading.Thread(target=self._run_pipeline, daemon=True)
        self.worker_thread.start()
        self.master.after(500, self._check_worker)

    def _run_pipeline(self):
        try:
            # ═══════════════════════════════════════════════════════════════
            # 1. Script Generation
            # ═══════════════════════════════════════════════════════════════
            self._update_status("AI generating script with Cloudflare (FREE)...")
            self._update_progress(10)

            from modules.script_generator import AdvancedScriptGenerator
            script_gen = AdvancedScriptGenerator()
            script = script_gen.generate_script(
                topic=self.state["topic"],
                length_minutes=self.state["length"],
                style=self.state["style"]
            )
            if not script:
                self._update_status("ERROR: Script generation failed.")
                return
            if self.cancel_flag.is_set(): return

            title       = script_gen.generate_title(self.state["topic"])
            description = script_gen.generate_description(self.state["topic"], script)
            tags        = script_gen.generate_tags(self.state["topic"])

            # ═══════════════════════════════════════════════════════════════
            # 2. AI Analysis (Quality, Viral, Hook)
            # ═══════════════════════════════════════════════════════════════
            analysis = self.ai_brain.analyze_video(
                video_id=f"preview_{int(time.time())}",
                topic=self.state["topic"], script=script,
                length_minutes=self.state["length"], num_clips=5,
                has_music=(self.state["music"] != "None"), has_subtitles=True
            )
            viral_report = self.yt_intel.predict_viral_potential(
                title=title, script=script, hook=script[:200], topic=self.state["topic"]
            )
            hook_score = self.yt_intel.score_hook_effectiveness(script[:200])
            self._update_status(
                f"AI: {analysis.quality_score:.0f}/100 | "
                f"Viral: {viral_report['viral_score']:.0f}/100 | "
                f"Hook: {hook_score['hook_score']:.0f}/100 | "
                f"~{viral_report['predicted_7day_views']:,} views"
            )
            self._update_progress(25)

            # ═══════════════════════════════════════════════════════════════
            # 3. Voiceover
            # ═══════════════════════════════════════════════════════════════
            self._update_status("Generating voiceover...")
            from modules.voice_engine import VoiceEngine
            voice_engine = VoiceEngine()
            timestamp = int(time.time())
            voice_path = os.path.abspath(f"temp/voiceover_{timestamp}.mp3")   # Absolute path
            voice_result = voice_engine.text_to_speech(
                text=script, voice_id=self.state["voice"], output_path=voice_path
            )
            if voice_result:
                voice_result = os.path.abspath(voice_result)      # ensure absolute
            if self.cancel_flag.is_set(): return
            self._update_progress(40)

            # ═══════════════════════════════════════════════════════════════
            # 4. Download video clips (script‑based keywords)
            # ═══════════════════════════════════════════════════════════════
            self._update_status(
                "Downloading clips from ALL free sources "
                "(Pexels+Pixabay+Coverr+Mixkit+Videvo)..."
            )
            from modules.all_free_apis import AllFreeAPIs
            from modules.settings_manager import get_api_key
            pexels_key  = get_api_key("pexels_api_key")
            pixabay_key = get_api_key("pixabay_api_key")
            keywords = _extract_keywords_from_script(script, self.state["topic"])
            apis = AllFreeAPIs(pexels_key=pexels_key, pixabay_key=pixabay_key)
            video_urls = apis.search_all_videos(keywords, count=15)
            clips = []
            for i, video_info in enumerate(video_urls[:6]):
                if self.cancel_flag.is_set(): return
                self._update_status(
                    f"Downloading clip {i+1} from {video_info.get('source', 'web')}..."
                )
                clip_path = apis.download_file(video_info["url"])
                if clip_path:
                    clips.append(os.path.abspath(clip_path))          # store absolute path
            if not clips:
                self._update_status("ERROR: No clips downloaded.")
                return
            self._update_status(
                f"Downloaded {len(clips)} clips from "
                f"{len(set(c.get('source','') for c in video_urls[:6]))} sources!"
            )
            self._update_progress(55)

            # ═══════════════════════════════════════════════════════════════
            # 5. Background Music (robust mood detection)
            # ═══════════════════════════════════════════════════════════════
            music_path = None
            if self.state["music"] != "None":
                try:
                    self._update_status("AI selecting best background music...")
                    mood = self.state["music"].lower() if self.state["music"] != "Auto (AI Picks)" else "cinematic"
                    if self.state["music"] == "Auto (AI Picks)":
                        script_lower = script.lower()
                        if any(w in script_lower for w in ['amazing','incredible','epic','powerful']):
                            mood = "epic"
                        elif any(w in script_lower for w in ['sad','emotional','tragic']):
                            mood = "calm"
                        elif any(w in script_lower for w in ['happy','fun','exciting']):
                            mood = "upbeat"
                    music_tracks = apis.search_free_music(mood)
                    # music_tracks could be None if there is a bug, so check carefully
                    if music_tracks and isinstance(music_tracks, list) and len(music_tracks) > 0:
                        track_url = music_tracks[0].get("url", "")
                        if track_url:
                            downloaded = apis.download_file(track_url)
                            if downloaded:
                                music_path = os.path.abspath(downloaded)
                                self._update_status("Background music ready!")
                except Exception as e:
                    logger.warning(f"Music skipped (non‑critical): {e}")
                    music_path = None
            if self.cancel_flag.is_set(): return
            self._update_progress(65)

            # ═══════════════════════════════════════════════════════════════
            # 6. Assemble Final Video
            # ═══════════════════════════════════════════════════════════════
            self._update_status("Assembling final 1080p video...")
            from modules.video_editor import create_video
            output_dir = "output"
            os.makedirs(output_dir, exist_ok=True)
            output_path = os.path.abspath(f"{output_dir}/video_{timestamp}.mp4")

            def video_progress(percent):
                self._update_progress(65 + int(percent * 0.2))

            video_path = create_video(
                clips=clips,
                audio_path=voice_result or voice_path,
                music_path=music_path,
                output_path=output_path,
                length_minutes=self.state["length"],
                title=title,
                progress_callback=video_progress
            )
            if not video_path or not os.path.exists(video_path):
                self._update_status("ERROR: Video creation failed")
                return
            if self.cancel_flag.is_set(): return
            self._update_progress(85)

            # ═══════════════════════════════════════════════════════════════
            # 7. Subtitles
            # ═══════════════════════════════════════════════════════════════
            self._update_status("Generating subtitles...")
            try:
                from modules.subtitle_engine import generate_subtitles, create_srt_file, burn_subtitles
                if voice_result and os.path.exists(voice_result):
                    subs = generate_subtitles(voice_result)
                    if subs:
                        srt_path = os.path.abspath(f"temp/subs_{timestamp}.srt")
                        create_srt_file(subs, srt_path)
                        subtitled_path = os.path.abspath(f"{output_dir}/video_{timestamp}_subtitled.mp4")
                        result = burn_subtitles(video_path, srt_path, subtitled_path)
                        if result and os.path.exists(result):
                            video_path = result
            except Exception as e:
                logger.warning(f"Subtitles failed: {e}")
            self._update_progress(95)

            # ═══════════════════════════════════════════════════════════════
            # 8. Save to Database & Cleanup
            # ═══════════════════════════════════════════════════════════════
            self._update_status("Saving to database...")
            from database.db_manager import save_video
            save_video(
                topic=self.state["topic"],
                video_type=self.state["style"],
                length_minutes=self.state["length"],
                script_text=script,
                voice_used=self.state["voice"]
            )
            logger.info(f"Video saved: {video_path}")
            self._update_progress(100)
            self._update_status(
                f"COMPLETE! Predicted views: ~{viral_report['predicted_7day_views']:,}"
            )
            # Clean up temp files
            for f in Path("temp").glob("video_*"):
                try: f.unlink()
                except: pass
            for f in Path("temp").glob("download_*"):
                try: f.unlink()
                except: pass
        except Exception as e:
            logger.error(f"Pipeline failed: {e}")
            self._update_status(f"Error: {str(e)[:100]}")

    def _update_status(self, msg: str):
        self.worker_queue.put(msg)
        logger.info(f"Pipeline: {msg}")

    def _update_progress(self, percent: int):
        self.progress_val.set(percent)
        self.progress_bar.set(percent / 100)

    def _check_worker(self):
        if self.worker_thread and self.worker_thread.is_alive():
            try:
                while not self.worker_queue.empty():
                    self.status_msg.set(self.worker_queue.get_nowait())
            except:
                pass
            self.master.after(500, self._check_worker)
        else:
            self.status_msg.set("Done! Check output/ folder for your video.")
            self.progress_bar.set(1.0)