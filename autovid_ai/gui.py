"""Desktop workspace. All network calls and rendering run outside Tk's UI thread."""

import json
import os
from pathlib import Path
import queue
import subprocess
import threading
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import webbrowser
import requests
from .database import Database
from .paths import DATA
from .pipeline import JobQueue
from .settings import Settings
from .script_generator import SAMPLE_SCRIPT, SAMPLE_TOPIC, SAMPLE_SOURCES, generate_script
from .trend_engine import get_trending_topics
from .voice_engine import windows_voices, synthesize
from .video_editor import export_vertical
from .explainers import DRONE_SCRIPT,DRONE_TOPIC,DRONE_SOURCES,PRESENTATIONS,plan_scenes

BG, PANEL, TEXT, MUTED, ACCENT = "#101827", "#192538", "#edf3fc", "#aabbd0", "#53c9b5"

HELP = """Start with one useful video

1. Open Create Video. Load the original backup explainer sample, or write your own script.
2. Check the facts, add source links, and make the explanation useful to a specific audience.
3. Choose a Windows voice in Settings. Offline Windows narration needs no key or account.
4. Add your own images or video, or enable Pexels after entering a free Pexels API key.
5. Review and create. Preview the finished MP4 in your usual video player.
6. Connect your YouTube account in Settings, then upload a selected video from My Videos.

Engineering explainer samples

In Create Video, choose How drones fly from the sample dropdown, then Load sample.
This sets up six original animated drone scenes with narrated explanations and source links.
The animation is a simplified technical diagram, not photorealistic footage or a general AI video model.
Keep six paragraphs if editing its narration. Other subjects need their own visuals or templates.

For other topics, choose Fast visual explainer for shorter shots and five-word caption groups.
Open Scene plan, refresh it, select a shot, and assign the specific media that illustrates that narration.
Editing the script clears assignments. Optional Pexels matching uses scene keywords, with an eight-query cap.
Review footage relevance yourself. Plans and measured scene lengths are exported as storyboard.json.

Free local AI (optional)

Install Ollama from https://ollama.com. In a terminal run: ollama pull qwen2.5:3b
Keep Ollama running, then use Draft with local AI. The first download can be several GB.
You can use another installed LOCAL model in Settings. Choose a model whose license permits your use.
Cloud model names ending in :cloud are disabled. No cloud script API is called.
Without Ollama, paste a script you wrote or prepared elsewhere.

YouTube setup

In Google Cloud Console create a project, enable YouTube Data API v3, and configure the
OAuth consent screen. While testing, add your Google account as a test user. Create OAuth
credentials of type Desktop app and download the JSON. Choose it in Settings and click
Connect YouTube. Complete Google's authorization screen in your browser.
Uploads default to private. Set audience, synthetic-media disclosure, title and description
before upload. Quotas and Google account restrictions still apply. Testing-mode refresh
tokens can expire; reconnect if necessary. Use YouTube Studio to check processing and visibility.
The API key used for topic discovery is separate from the OAuth JSON used for uploads.

Pexels footage

Get a free key at https://www.pexels.com/api. Credits are saved with each video and added
to the suggested description. Respect the Pexels license and rights of depicted people.
The app uses local title cards if footage is unavailable. Stock visuals alone do not create
original educational value. Add your own explanations, diagrams and examples.

Narration, captions and music

Windows speech uses voices installed on this PC. Add voices through Windows language settings.
Optional Edge TTS sends your script to Microsoft's online speech service and can stop working;
it is not a paid service integration or a guaranteed production service. Review voice usage terms.
Caption scene boundaries use measured audio; word timing within each scene is estimated.
Review captions before publishing. No Whisper model or GPU is required.
Use only background music you have permission to publish commercially. No music is downloaded.
Videos use fades through black; they do not currently use overlapping crossfade transitions.

TikTok and Instagram

Create a Vertical 9:16 video for these platforms and post the MP4 manually using their official apps.
My Videos can also crop a landscape video to vertical, but edge content and captions may be cut off.
Create vertically from the start for the best result. Automatic social posting and CAPTCHA solving
are not implemented. No social account passwords or session cookies are collected.

Your budget and channel

No paid API provider, subscription or card details are needed by this application.
Your computer, electricity, storage and internet are still your responsibility. Free services have quotas.
Earnings are not automatic: YouTube requires eligibility and original, authentic content.
Mass-produced or repetitive uploads may be ineligible for monetization. Begin with a small set
of carefully reviewed videos, learn which explanations help viewers, and improve them.
Policy: https://support.google.com/youtube/answer/1311392

Data and recovery

Finished files: data/output. History: data/autovid.db. Credentials: data/config.
Credentials are encrypted with a local key. Someone who can read both the key and settings
can decrypt them; protect your Windows account and do not share data/config.
Jobs run one at a time. Cancellation takes effect between narration chunks or during encoding.
After a crash, unfinished jobs are marked interrupted. Resubmit from your saved script.
An uncertain upload is not retried automatically; check YouTube Studio to avoid duplicates.
This desktop app is separate from the old unfinished FastAPI scaffold in src/.
"""


def open_local(path):
    path = str(Path(path).resolve())
    if os.name == "nt":
        os.startfile(path)
    else:
        subprocess.Popen(["open" if __import__("sys").platform == "darwin" else "xdg-open", path])


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("AutoVidAI — Automated Video Creator")
        self.geometry("1280x820")
        self.minsize(1024, 700)
        self.configure(bg=BG)
        self.store, self.database = Settings(), Database()
        self.jobs = JobQueue(self.database, self.store)
        self.messages = queue.Queue()
        self.media, self.music = [], ""
        self.scene_media = {}
        self.active_job = None
        self.operations = 0
        self.setup_theme()
        self.build_shell()
        self.build_dashboard()
        self.build_creator()
        self.build_trends()
        self.build_history()
        self.build_queue()
        self.build_settings()
        self.build_help()
        self.show("Dashboard")
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.after(200, self.poll)
        self.after(500, self.load_voices)

    def setup_theme(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure(".", background=BG, foreground=TEXT, font=("Segoe UI", 10))
        style.configure("TFrame", background=BG)
        style.configure("TLabel", background=BG, foreground=TEXT)
        style.configure("Muted.TLabel", foreground=MUTED)
        style.configure("Title.TLabel", font=("Segoe UI", 25, "bold"))
        style.configure("Section.TLabel", font=("Segoe UI", 13, "bold"))
        style.configure("TButton", background=PANEL, foreground=TEXT, padding=(12, 9), borderwidth=0)
        style.map("TButton", background=[("active", "#28435d"), ("disabled", "#202a38")])
        style.configure("Accent.TButton", background="#227b70", font=("Segoe UI", 10, "bold"))
        style.configure("TEntry", fieldbackground=PANEL, foreground=TEXT, insertcolor=TEXT, padding=7)
        style.configure("TCombobox", fieldbackground=PANEL, foreground=TEXT, padding=6)
        style.map("TCombobox", fieldbackground=[("readonly", PANEL)], foreground=[("readonly", TEXT)])
        style.configure("Treeview", background=PANEL, fieldbackground=PANEL, foreground=TEXT, rowheight=34)
        style.configure("Treeview.Heading", background="#24354d", foreground=TEXT, padding=8)
        style.map("Treeview", background=[("selected", "#246458")])
        style.configure("TProgressbar", background=ACCENT, troughcolor=PANEL)
        style.configure("TCheckbutton", foreground=TEXT, background=BG)
        self.option_add("*TCombobox*Listbox.background", PANEL)
        self.option_add("*TCombobox*Listbox.foreground", TEXT)

    def build_shell(self):
        sidebar = tk.Frame(self, bg=PANEL, width=205)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)
        tk.Label(sidebar, text="AutoVidAI", bg=PANEL, fg=ACCENT, font=("Segoe UI", 23, "bold")).pack(pady=(28, 2))
        tk.Label(sidebar, text="CREATE • REVIEW • PUBLISH", bg=PANEL, fg=MUTED, font=("Segoe UI", 8)).pack(pady=(0, 30))
        self.pages, self.nav = {}, {}
        self.body = ttk.Frame(self, padding=24)
        self.body.pack(side="left", fill="both", expand=True)
        self.canvas = tk.Canvas(self.body, bg=BG, highlightthickness=0)
        scroll = ttk.Scrollbar(self.body, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.content = ttk.Frame(self.canvas)
        self.content_window = self.canvas.create_window((0, 0), window=self.content, anchor="nw")
        self.current_page = None
        self.canvas.bind("<Configure>", self.layout_content)
        self.content.bind("<Configure>", self.layout_content)
        self.bind("<MouseWheel>", self.scroll_content)
        for name in ("Dashboard", "Create Video", "Trending Topics", "My Videos", "Upload Queue", "Settings", "Help & Guide"):
            button = ttk.Button(sidebar, text=name, command=lambda n=name: self.show(n))
            button.pack(fill="x", padx=15, pady=5)
            self.nav[name] = button
            self.pages[name] = ttk.Frame(self.content)
        tk.Label(sidebar, text="LOCAL FIRST\n$0 paid API calls\nYou control each upload", bg=PANEL, fg=MUTED,
                 justify="left", font=("Segoe UI", 10)).pack(side="bottom", anchor="w", padx=24, pady=25)

    def heading(self, frame, title, subtitle):
        ttk.Label(frame, text=title, style="Title.TLabel").pack(anchor="w")
        ttk.Label(frame, text=subtitle, style="Muted.TLabel", wraplength=900).pack(anchor="w", pady=(4, 18))

    def text_box(self, parent, height=8):
        frame = ttk.Frame(parent)
        frame.pack(fill="both", expand=True, pady=5)
        widget = tk.Text(frame, height=height, wrap="word", bg=PANEL, fg=TEXT, insertbackground=TEXT,
                         relief="flat", padx=12, pady=10, font=("Segoe UI", 11), undo=True)
        bar = ttk.Scrollbar(frame, command=widget.yview)
        widget.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        widget.pack(side="left", fill="both", expand=True)
        return widget

    def build_dashboard(self):
        page = self.pages["Dashboard"]
        self.heading(page, "Make something worth watching.", "Turn your knowledge into useful videos. Review every script and preview every export.")
        cards = ttk.Frame(page)
        cards.pack(fill="x", pady=20)
        self.stats = []
        for title in ("Videos created", "Uploaded to YouTube", "In progress"):
            box = tk.Frame(cards, bg=PANEL, padx=24, pady=20)
            box.pack(side="left", fill="both", expand=True, padx=(0, 12))
            label = tk.Label(box, text="0", bg=PANEL, fg=ACCENT, font=("Segoe UI", 32, "bold"))
            label.pack(anchor="w")
            tk.Label(box, text=title, bg=PANEL, fg=MUTED).pack(anchor="w")
            self.stats.append(label)
        ttk.Button(page, text="Create your first video →", style="Accent.TButton", command=lambda: self.show("Create Video")).pack(anchor="w", pady=15)
        ttk.Label(page, text="A practical starting point", style="Section.TLabel").pack(anchor="w", pady=(24, 8))
        ttk.Label(page, text="Choose a focused question you can explain well. Add a useful example, verify the facts, and use visuals you have permission to publish. The included backup explainer lets you try the full workflow without an AI account.",
                  wraplength=800, style="Muted.TLabel").pack(anchor="w")
        ttk.Label(page, text="Recent activity", style="Section.TLabel").pack(anchor="w", pady=(24, 8))
        self.activity = self.text_box(page, 8)
        self.activity.configure(state="disabled")

    def build_creator(self):
        page = self.pages["Create Video"]
        self.heading(page, "Create a video", "1 Topic   →   2 Settings   →   3 Voice   →   4 Review script   →   5 Render & preview")
        top = ttk.Frame(page)
        top.pack(fill="x")
        ttk.Label(top, text="Topic / video title").grid(row=0, column=0, sticky="w")
        self.topic = tk.StringVar()
        self.sample_choice = tk.StringVar(value="Backup explainer")
        ttk.Combobox(top,textvariable=self.sample_choice,values=["Backup explainer","How drones fly"],state="readonly",width=23).grid(row=0,column=1,columnspan=2,sticky="e")
        ttk.Entry(top, textvariable=self.topic).grid(row=1, column=0, sticky="ew", padx=(0, 10), pady=5)
        ttk.Button(top, text="Load sample", command=self.load_sample).grid(row=1, column=1, padx=4)
        ttk.Button(top, text="Draft with local AI", command=self.draft).grid(row=1, column=2, padx=4)
        top.columnconfigure(0, weight=1)
        settings = ttk.Frame(page)
        settings.pack(fill="x", pady=10)
        self.minutes = tk.StringVar(value="3")
        self.style = tk.StringVar(value="Educational")
        self.format = tk.StringVar(value="Landscape 16:9")
        self.language = tk.StringVar(value="English")
        for column, (title, variable, values) in enumerate([
            ("Target minutes (AI draft)", self.minutes, ["0.5","1"]+[str(n) for n in range(2, 11)]),
            ("Style", self.style, ["Educational", "How it works", "Documentary", "Motivational", "News-Style"]),
            ("Format · 1080p", self.format, ["Landscape 16:9", "Vertical 9:16"]),
            ("Language", self.language, ["English", "Urdu", "Hindi", "Arabic", "Spanish"]),
        ]):
            ttk.Label(settings, text=title).grid(row=0, column=column, sticky="w", padx=(0, 10))
            ttk.Combobox(settings, textvariable=variable, values=values, state="readonly", width=20).grid(row=1, column=column, sticky="ew", padx=(0, 10), pady=5)
            settings.columnconfigure(column, weight=1)
        visual_row = ttk.Frame(page)
        visual_row.pack(fill="x",pady=(0,8))
        ttk.Label(visual_row,text="Visual mode").pack(side="left",padx=(0,12))
        self.presentation = tk.StringVar(value="Footage & cards")
        mode_picker = ttk.Combobox(visual_row,textvariable=self.presentation,values=PRESENTATIONS,state="readonly",width=32)
        mode_picker.pack(side="left")
        mode_picker.bind("<<ComboboxSelected>>",lambda event:self.clear_scene_media())
        ttk.Label(visual_row,text="Drone animation has six topic-specific scenes.",style="Muted.TLabel").pack(side="left",padx=12)
        self.voice_hint = ttk.Label(page, text="Voice: Windows default · Change or preview in Settings", style="Muted.TLabel")
        self.voice_hint.pack(anchor="w")
        notebook = ttk.Notebook(page)
        notebook.pack(fill="both", expand=True, pady=10)
        narration, research, visuals = ttk.Frame(notebook, padding=8), ttk.Frame(notebook, padding=8), ttk.Frame(notebook, padding=8)
        notebook.add(narration, text="Narration script")
        notebook.add(research, text="Research & sources")
        notebook.add(visuals, text="Visuals & music")
        storyboard = ttk.Frame(notebook,padding=8)
        notebook.add(storyboard,text="Scene plan")
        ttk.Label(storyboard,text="Review each shot. For footage modes, assign a specific image or clip to a narration scene. Editing the script clears assignments.",wraplength=800).pack(anchor="w")
        self.plan_tree = ttk.Treeview(storyboard,columns=("number","narration","visual"),show="headings",height=6)
        for key,title,width in [("number","Shot",45),("narration","Narration",400),("visual","Visual / assigned media",300)]:
            self.plan_tree.heading(key,text=title)
            self.plan_tree.column(key,width=width,stretch=key!="number")
        self.plan_tree.pack(fill="both",expand=True,pady=8)
        plan_actions = ttk.Frame(storyboard)
        plan_actions.pack(fill="x")
        ttk.Button(plan_actions,text="Refresh scene plan",command=self.refresh_plan).pack(side="left")
        ttk.Button(plan_actions,text="Assign selected shot's media",command=self.assign_scene_media).pack(side="left",padx=8)
        ttk.Button(plan_actions,text="Clear shot assignments",command=self.clear_scene_media).pack(side="left")
        self.script = self.text_box(narration, 10)
        self.word_label = ttk.Label(narration, text="0 words · Actual duration follows your narration", style="Muted.TLabel")
        self.word_label.pack(anchor="w")
        self.script.bind("<<Modified>>", self.script_changed)
        ttk.Label(research, text="Add verified facts, notes and source URLs. Local AI uses these notes; sources are saved with your video.", wraplength=800).pack(anchor="w")
        self.sources = self.text_box(research, 8)
        self.stock = tk.BooleanVar(value=False)
        ttk.Checkbutton(visuals, text="Use free Pexels footage (requires your free API key)", variable=self.stock).pack(anchor="w", pady=5)
        self.keywords = tk.StringVar()
        ttk.Label(visuals, text="Stock footage search terms (optional)").pack(anchor="w")
        ttk.Entry(visuals, textvariable=self.keywords).pack(fill="x", pady=5)
        ttk.Label(visuals, text="Footage provided by Pexels — pexels.com", foreground=ACCENT, cursor="hand2").pack(anchor="w", pady=5)
        ttk.Button(visuals, text="Add your own images / clips", command=self.pick_media).pack(anchor="w", pady=5)
        self.media_label = ttk.Label(visuals, text="No local media · Original text cards will be created", style="Muted.TLabel", wraplength=800)
        self.media_label.pack(anchor="w")
        ttk.Button(visuals, text="Choose licensed background music", command=self.pick_music).pack(anchor="w", pady=(18, 5))
        self.music_label = ttk.Label(visuals, text="No music · Narration only", style="Muted.TLabel")
        self.music_label.pack(anchor="w")
        ttk.Button(visuals, text="Clear selected media & music", command=self.clear_media).pack(anchor="w", pady=8)
        self.reviewed, self.captions = tk.BooleanVar(value=False), tk.BooleanVar(value=True)
        ttk.Checkbutton(page, text="I reviewed the facts, narration and rights to the selected media / music.", variable=self.reviewed).pack(anchor="w")
        ttk.Checkbutton(page, text="Burn in captions (estimated word timing)", variable=self.captions).pack(anchor="w")
        actions = ttk.Frame(page)
        actions.pack(fill="x", pady=10)
        ttk.Button(actions, text="Review & create · $0 paid APIs", style="Accent.TButton", command=self.create).pack(side="left")
        ttk.Button(actions, text="Cancel active render", command=lambda: self.jobs.cancel(self.active_job)).pack(side="left", padx=10)
        self.progress_value = tk.DoubleVar(value=0)
        ttk.Progressbar(page, variable=self.progress_value, maximum=100).pack(fill="x")
        self.progress_label = ttk.Label(page, text="Ready. Creating a video does not upload it.", wraplength=850, style="Muted.TLabel")
        self.progress_label.pack(anchor="w", pady=5)

    def build_trends(self):
        page = self.pages["Trending Topics"]
        self.heading(page, "Find a topic to explore", "Live source topics are cached for six hours. Popularity is a research signal, not permission to copy someone’s video.")
        ttk.Button(page, text="Fetch current topics", command=self.fetch_trends).pack(anchor="w", pady=10)
        self.trends = ttk.Treeview(page, columns=("topic", "source"), show="headings")
        self.trends.heading("topic", text="Topic")
        self.trends.heading("source", text="Source")
        self.trends.column("topic", width=600)
        self.trends.column("source", width=250)
        self.trends.pack(fill="both", expand=True, pady=10)
        ttk.Button(page, text="Use selected topic", command=self.select_trend).pack(anchor="w")
        self.trend_results = []

    def build_history(self):
        page = self.pages["My Videos"]
        self.heading(page, "Your video library", "Preview the export, then edit the upload details. Uploads use your connected YouTube account.")
        self.history = ttk.Treeview(page, columns=("id", "topic", "status", "upload"), show="headings")
        for key, title, width in (("id", "ID", 45), ("topic", "Topic", 420), ("status", "Video", 100), ("upload", "YouTube", 150)):
            self.history.heading(key, text=title)
            self.history.column(key, width=width, stretch=key=="topic")
        self.history.pack(fill="both", expand=True)
        self.history.bind("<Double-1>", lambda e: self.preview())
        row = ttk.Frame(page)
        row.pack(fill="x", pady=12)
        for text, command in (("Preview", self.preview), ("Open folder", self.open_folder),
                              ("Upload to YouTube", self.upload_dialog), ("Export vertical", self.vertical), ("Refresh", self.refresh)):
            ttk.Button(row, text=text, command=command).pack(side="left", padx=(0, 6))
        ttk.Button(page, text="Check / resolve an uncertain upload", command=self.resolve_upload).pack(anchor="w")
        ttk.Label(page, text="MP4, narration WAV, thumbnail, captions, editable metadata and credits are saved together.", style="Muted.TLabel").pack(anchor="w", pady=8)

    def build_queue(self):
        page = self.pages["Upload Queue"]
        self.heading(page, "Jobs & upload history", "Jobs run one at a time. Completed videos wait for your upload action; failures never trigger paid fallbacks.")
        self.queue_text = self.text_box(page, 20)
        self.queue_text.configure(state="disabled")
        ttk.Button(page, text="Refresh", command=self.refresh).pack(anchor="w", pady=10)

    def build_settings(self):
        page = self.pages["Settings"]
        self.heading(page, "Free tools, your accounts", "Keys and OAuth tokens are encrypted locally. No paid-provider credentials are collected.")
        form = ttk.Frame(page)
        form.pack(fill="x")
        current = self.store.load()
        self.setting_vars = {}
        fields = [
            ("model", "Local Ollama model", None),
            ("voice_provider", "Narration provider", ["windows", "edge"]),
            ("voice", "Installed Windows voice", [""]),
            ("edge_voice", "Optional Edge voice ID", None),
            ("pexels_key", "Free Pexels API key", None),
            ("youtube_api_key", "YouTube API key (topic discovery)", None),
            ("client_secrets", "Google Desktop OAuth JSON", None),
            ("region", "YouTube region code", None),
        ]
        for row, (key, title, values) in enumerate(fields):
            ttk.Label(form, text=title).grid(row=row, column=0, sticky="w", pady=7, padx=(0, 15))
            variable = tk.StringVar(value=str(current[key]))
            self.setting_vars[key] = variable
            if values is not None:
                widget = ttk.Combobox(form, textvariable=variable, values=values, state="readonly")
            else:
                widget = ttk.Entry(form, textvariable=variable, show="•" if key.endswith("key") else "")
            widget.grid(row=row, column=1, sticky="ew", pady=7)
            if key == "voice":
                self.voice_combo = widget
            if key == "client_secrets":
                ttk.Button(form, text="Browse", command=self.pick_oauth).grid(row=row, column=2, padx=8)
        form.columnconfigure(1, weight=1)
        buttons = ttk.Frame(page)
        buttons.pack(fill="x", pady=15)
        for title, command in (("Save settings", self.save_settings), ("Preview voice", self.preview_voice),
                                ("Test local AI", self.test_ollama), ("Test Pexels", self.test_pexels)):
            ttk.Button(buttons, text=title, command=command).pack(side="left", padx=(0, 10))
        youtube = ttk.Frame(page)
        youtube.pack(fill="x", pady=5)
        ttk.Button(youtube, text="Connect YouTube", style="Accent.TButton", command=self.connect_youtube).pack(side="left")
        ttk.Button(youtube, text="Disconnect locally", command=self.disconnect_youtube).pack(side="left", padx=10)
        self.connection_label = ttk.Label(page, text="", style="Muted.TLabel")
        self.connection_label.pack(anchor="w", pady=12)
        ttk.Label(page, text="Windows voices stay offline. Optional Edge TTS needs internet and sends narration text to Microsoft. Pick a voice matching your script’s language. Local AI requires Ollama and a downloaded model; no paid fallback is used.",
                  style="Muted.TLabel", wraplength=850).pack(anchor="w", pady=10)
        ttk.Button(page, text="Open local output folder", command=lambda: open_local(DATA / "output")).pack(anchor="w", pady=10)

    def build_help(self):
        page = self.pages["Help & Guide"]
        self.heading(page, "From your first script to YouTube", "Setup, publishing, data storage and the limits of the free workflow.")
        text = self.text_box(page, 25)
        text.insert("1.0", HELP)
        text.configure(state="disabled")

    def show(self, name):
        for frame in self.pages.values():
            frame.pack_forget()
        self.pages[name].pack(fill="both", expand=True)
        self.current_page = self.pages[name]
        self.canvas.yview_moveto(0)
        self.after_idle(self.layout_content)
        self.refresh()

    def layout_content(self, event=None):
        if self.current_page is None:
            return
        height = max(self.canvas.winfo_height(), self.current_page.winfo_reqheight())
        width = self.canvas.winfo_width()
        self.canvas.itemconfigure(self.content_window, width=width, height=height)
        self.canvas.configure(scrollregion=(0, 0, width, height))

    def scroll_content(self, event):
        if str(event.widget).startswith(str(self.content)) and not isinstance(event.widget, (tk.Text, ttk.Treeview, ttk.Combobox)):
            self.canvas.yview_scroll(-int(event.delta / 120), "units")

    def refresh(self):
        records = self.database.videos()
        complete = [r for r in records if r["status"] in {"created", "uploaded"}]
        counts = [len(complete), sum(bool(r["youtube_id"]) for r in records), sum(r["status"] in {"processing", "queued"} for r in records)]
        for label, count in zip(self.stats, counts):
            label.configure(text=str(count))
        selected = self.history.selection()
        self.history.delete(*self.history.get_children())
        for record in records:
            self.history.insert("", "end", iid=str(record["id"]), values=(record["id"], record["topic"], record["status"], record["upload_state"]))
        if selected and self.history.exists(selected[0]):
            self.history.selection_set(selected[0])
        activity = "\n\n".join(f"#{r['id']} · {r['topic']}\n{r['status']} · {r['progress']}% · {r['message']}" for r in records[:8])
        self.replace_text(self.activity, activity or "No videos yet. Open Create Video to begin.")
        uploads = self.database.uploads()
        self.replace_text(self.queue_text, activity + "\n\nUPLOAD ATTEMPTS\n\n" + "\n".join(
            f"Video #{r['video_id']} · {r['status']} · {r['post_url'] or r['message']}" for r in uploads))
        connected = bool(self.store.load().get("youtube_token"))
        self.connection_label.configure(text="YouTube authorization saved locally" if connected else "YouTube is not connected")

    @staticmethod
    def replace_text(widget, text):
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        widget.insert("1.0", text)
        widget.configure(state="disabled")

    def background(self, task, done=lambda result: None):
        self.operations += 1
        def worker():
            try:
                self.messages.put((done, task(), None))
            except Exception as error:
                self.messages.put((None, None, str(error)))
        threading.Thread(target=worker, daemon=True).start()

    def poll(self):
        changed = False
        while True:
            try:
                video_id, value, message = self.jobs.events.get_nowait()
            except queue.Empty:
                break
            self.progress_value.set(value)
            self.progress_label.configure(text=f"Video #{video_id}: {message[:300]}")
            changed = True
        while True:
            try:
                done, result, error = self.messages.get_nowait()
            except queue.Empty:
                break
            self.operations -= 1
            if error:
                messagebox.showerror("AutoVidAI", error, parent=self)
            elif done:
                done(result)
            changed = True
        if changed:
            self.refresh()
        self.after(250, self.poll)

    def script_changed(self, event=None):
        if self.script.edit_modified():
            count = len(self.script.get("1.0", "end").split())
            self.word_label.configure(text=f"{count} words · About {count/125:.1f} minutes · Actual duration follows narration")
            self.reviewed.set(False)
            self.scene_media.clear()
            self.plan_tree.delete(*self.plan_tree.get_children())
            self.script.edit_modified(False)

    def load_sample(self):
        if self.script.get("1.0", "end").strip() and not messagebox.askyesno("Replace script?", "Replace the current script with the sample?", parent=self):
            return
        drone = self.sample_choice.get() == "How drones fly"
        self.topic.set(DRONE_TOPIC if drone else SAMPLE_TOPIC)
        self.presentation.set("Animated drone explainer" if drone else "Footage & cards")
        self.format.set("Vertical 9:16" if drone else "Landscape 16:9")
        self.style.set("How it works" if drone else "Educational")
        self.minutes.set("1" if drone else "3")
        self.script.delete("1.0", "end")
        self.script.insert("1.0", DRONE_SCRIPT if drone else SAMPLE_SCRIPT)
        self.sources.delete("1.0", "end")
        self.sources.insert("1.0", (DRONE_SOURCES if drone else SAMPLE_SOURCES) + "\nVerify the advice and adapt the examples to your audience before publishing.")
        if drone:
            self.stock.set(False)
        self.scene_media.clear()
        self.after_idle(self.refresh_plan)

    def draft(self):
        topic = self.topic.get().strip()
        if not topic:
            messagebox.showinfo("Choose a topic", "Enter a focused topic first.", parent=self)
            return
        if self.script.get("1.0", "end").strip() and not messagebox.askyesno("Replace draft?", "Replace the current script with a new local AI draft?", parent=self):
            return
        settings = self.store.load()
        if self.presentation.get() == "Animated drone explainer":
            messagebox.showinfo("Topic-specific animation","Use the How drones fly sample for its six animated scenes. For a new topic, select Fast visual explainer and plan matching footage.",parent=self)
            return
        args = (topic, float(self.minutes.get()), self.style.get(), settings["model"], self.language.get(), self.sources.get("1.0", "end").strip())
        self.progress_label.configure(text="Writing a local draft. This may take a few minutes; check the result before rendering.")
        def done(text):
            self.script.delete("1.0", "end")
            self.script.insert("1.0", text)
            self.progress_label.configure(text="Draft ready. Review the facts and add your own examples.")
        self.background(lambda: generate_script(*args), done)

    def pick_media(self):
        self.media = list(filedialog.askopenfilenames(parent=self, title="Choose media you have permission to publish", filetypes=[("Videos and images", "*.mp4 *.mov *.mkv *.png *.jpg *.jpeg *.webp")]))
        self.media_label.configure(text=f"{len(self.media)} local media files selected")
        self.reviewed.set(False)

    def pick_music(self):
        self.music = filedialog.askopenfilename(parent=self, title="Choose music you have permission to publish", filetypes=[("Audio", "*.mp3 *.wav *.m4a *.ogg")])
        self.music_label.configure(text=Path(self.music).name if self.music else "No music")
        self.reviewed.set(False)

    def clear_media(self):
        self.media, self.music = [], ""
        self.media_label.configure(text="No local media · Original text cards will be created")
        self.music_label.configure(text="No music · Narration only")

    def create(self):
        options = {"topic": self.topic.get(), "script": self.script.get("1.0", "end").strip(),
                   "sources": self.sources.get("1.0", "end").strip(), "media": list(self.media), "music": self.music,
                   "stock": self.stock.get(), "keywords": self.keywords.get(), "format": self.format.get(),
                   "style": self.style.get(), "language": self.language.get(), "reviewed": self.reviewed.get(),
                   "presentation":self.presentation.get(),"scene_media":dict(self.scene_media),
                   "subtitles": self.captions.get()}
        try:
            from .pipeline import validate_options
            validate_options(options)
            if options["stock"] and not self.store.load()["pexels_key"]:
                raise ValueError("Add a free Pexels key in Settings or turn off stock footage")
            if not messagebox.askokcancel("Ready to create", f"{options['topic']}\n\n{len(options['script'].split())} words · {options['format']} · 1080p\nPaid API cost: $0\nYour computer will render the video. Nothing will be uploaded.", parent=self):
                return
            self.active_job = self.jobs.submit(options)
            self.progress_label.configure(text=f"Video #{self.active_job} queued")
            self.progress_value.set(0)
            self.refresh()
        except Exception as error:
            messagebox.showerror("Cannot create yet", str(error), parent=self)

    def refresh_plan(self):
        try:
            scenes = plan_scenes(self.script.get("1.0","end").strip(),self.topic.get(),self.presentation.get())
        except ValueError as error:
            messagebox.showinfo("Scene plan",str(error),parent=self)
            return
        self.plan_tree.delete(*self.plan_tree.get_children())
        for index,scene in enumerate(scenes):
            visual = Path(self.scene_media[str(index)]).name if str(index) in self.scene_media else scene["visual"]
            self.plan_tree.insert("","end",iid=str(index),values=(index+1,scene["text"],visual))

    def assign_scene_media(self):
        if self.presentation.get() == "Animated drone explainer":
            messagebox.showinfo("Original animation","The drone preset draws its own six scenes. Choose a footage mode to assign your own files.",parent=self)
            return
        selected = self.plan_tree.selection()
        if not selected:
            messagebox.showinfo("Choose a scene","Refresh the scene plan and select the narration shot you want to illustrate.",parent=self)
            return
        path = filedialog.askopenfilename(parent=self,title="Choose media for this narration shot",filetypes=[("Videos and images","*.mp4 *.mov *.mkv *.png *.jpg *.jpeg *.webp")])
        if path:
            self.scene_media[selected[0]] = path
            self.reviewed.set(False)
            self.refresh_plan()

    def clear_scene_media(self):
        self.scene_media.clear()
        self.reviewed.set(False)
        self.refresh_plan()

    def fetch_trends(self):
        settings = self.store.load()
        def done(topics):
            self.trend_results = topics
            self.trends.delete(*self.trends.get_children())
            for index, topic in enumerate(topics):
                self.trends.insert("", "end", iid=str(index), values=(topic["title"], topic["source"]))
        self.background(lambda: get_trending_topics(self.database, settings), done)

    def select_trend(self):
        selected = self.trends.selection()
        if selected:
            item = self.trend_results[int(selected[0])]
            self.topic.set(item["title"][:200])
            self.sources.insert("end", "\nTopic inspiration (verify separately): " + item["url"])
            self.show("Create Video")

    def selected_video(self):
        selected = self.history.selection()
        if not selected:
            messagebox.showinfo("Select a video", "Choose a row in the video library first.", parent=self)
            return None
        return self.database.get(int(selected[0]))

    def preview(self):
        record = self.selected_video()
        if record and record["result"].get("video"):
            try:
                open_local(record["result"]["video"])
            except OSError as error:
                messagebox.showerror("Preview unavailable", str(error), parent=self)

    def open_folder(self):
        record = self.selected_video()
        if record and record["result"].get("folder"):
            open_local(record["result"]["folder"])

    def vertical(self):
        record = self.selected_video()
        if not record or not record["result"].get("video"):
            return
        if not messagebox.askokcancel("Vertical export", "This center-crops the video; captions at the edges may be cut off. Creating a Vertical 9:16 video from the start gives better results. Continue?", parent=self):
            return
        target = Path(record["result"]["folder"]) / "vertical.mp4"
        self.background(lambda: export_vertical(record["result"]["video"], target), lambda p: open_local(p.parent))

    def pick_oauth(self):
        path = filedialog.askopenfilename(parent=self, filetypes=[("Google OAuth credentials", "*.json")])
        if path:
            self.setting_vars["client_secrets"].set(path)

    def save_settings(self, notify=True):
        values = {key: variable.get().strip() for key, variable in self.setting_vars.items()}
        if not values["model"] or values["model"].lower().endswith("cloud"):
            messagebox.showerror("Local model required", "Choose an installed local Ollama model, without the :cloud suffix.", parent=self)
            return False
        if len(values["region"]) != 2 or not values["region"].isalpha():
            messagebox.showerror("Region", "Use a two-letter region code such as PK, US or GB.", parent=self)
            return False
        self.store.save(values)
        voice_name = values["edge_voice"] if values["voice_provider"] == "edge" else values["voice"] or "Windows default"
        self.voice_hint.configure(text=f"Voice: {values['voice_provider']} · {voice_name}")
        if notify:
            messagebox.showinfo("Saved", "Settings saved locally.", parent=self)
        return True

    def load_voices(self):
        def done(voices):
            self.voice_combo.configure(values=["", *voices])
        self.background(windows_voices, done)

    def preview_voice(self):
        if self.save_settings(False):
            settings = self.store.load()
            target = DATA / "temp" / "voice_preview.wav"
            self.background(lambda: synthesize("Welcome to AutoVidAI. Let us learn something useful today.", target, settings), open_local)

    def test_ollama(self):
        if not self.save_settings(False):
            return
        model = self.store.load()["model"]
        def task():
            try:
                result = requests.get("http://127.0.0.1:11434/api/tags", timeout=(5, 20))
                result.raise_for_status()
            except requests.RequestException as error:
                raise RuntimeError("Start Ollama first. See Help & Guide for setup.") from error
            models = [item["name"] for item in result.json().get("models", [])]
            if model not in models and model + ":latest" not in models:
                raise RuntimeError(f"Ollama is running, but {model} is not installed. Run: ollama pull {model}")
            return "Local model is installed and Ollama is running."
        self.background(task, lambda text: messagebox.showinfo("Local AI", text, parent=self))

    def test_pexels(self):
        if not self.save_settings(False):
            return
        key = self.store.load()["pexels_key"]
        def task():
            if not key:
                raise ValueError("Enter your free Pexels API key first.")
            result = requests.get("https://api.pexels.com/v1/videos/search", params={"query": "nature", "per_page": 1}, headers={"Authorization": key}, timeout=(10, 30))
            if not result.ok:
                raise RuntimeError(f"Pexels returned HTTP {result.status_code}. Check your key and free quota.")
            return "Free Pexels API connection works."
        self.background(task, lambda text: messagebox.showinfo("Pexels", text, parent=self))

    def connect_youtube(self):
        if self.save_settings(False):
            from .upload_manager import credentials
            self.background(lambda: bool(credentials(self.store, authorize=True)), lambda _: messagebox.showinfo("YouTube connected", "Authorization saved. You can now upload a reviewed video from My Videos.", parent=self))

    def disconnect_youtube(self):
        self.store.save({"youtube_token": ""})
        self.refresh()
        messagebox.showinfo("Disconnected locally", "The local token was removed. You can also revoke access in your Google Account security settings.", parent=self)

    def upload_dialog(self):
        record = self.selected_video()
        if not record or not record["result"].get("video"):
            return
        if record["youtube_id"]:
            webbrowser.open("https://www.youtube.com/watch?v=" + record["youtube_id"])
            return
        if not self.store.load().get("youtube_token"):
            messagebox.showinfo("Connect YouTube", "Open Settings and connect your YouTube account first.", parent=self)
            return
        dialog = tk.Toplevel(self)
        dialog.title("Review YouTube upload")
        dialog.geometry("780x710")
        dialog.configure(bg=BG)
        frame = ttk.Frame(dialog, padding=20)
        frame.pack(fill="both", expand=True)
        meta = record["result"]["metadata"]
        ttk.Label(frame, text="Review before uploading", style="Section.TLabel").pack(anchor="w")
        title = tk.StringVar(value=meta["title"])
        ttk.Label(frame, text="Title · 100 characters maximum").pack(anchor="w", pady=(12, 3))
        ttk.Entry(frame, textvariable=title).pack(fill="x")
        ttk.Label(frame, text="Description · Sources and credits are included").pack(anchor="w", pady=(12, 3))
        description = self.text_box(frame, 8)
        description.insert("1.0", meta["description"])
        tags = tk.StringVar(value=", ".join(meta["tags"]))
        ttk.Label(frame, text="Tags · separated by commas").pack(anchor="w")
        ttk.Entry(frame, textvariable=tags).pack(fill="x", pady=4)
        privacy = tk.StringVar(value="private")
        ttk.Label(frame, text="Visibility").pack(anchor="w")
        ttk.Combobox(frame, textvariable=privacy, values=["private", "unlisted", "public"], state="readonly").pack(anchor="w", pady=5)
        kids, synthetic, reviewed = tk.BooleanVar(), tk.BooleanVar(), tk.BooleanVar()
        ttk.Checkbutton(frame, text="This content is made for kids", variable=kids).pack(anchor="w")
        ttk.Checkbutton(frame, text="Contains realistic altered or synthetic media requiring disclosure", variable=synthetic).pack(anchor="w")
        ttk.Checkbutton(frame, text="I previewed the video and verified the audience, disclosures and publishing rights.", variable=reviewed).pack(anchor="w", pady=10)
        def upload():
            if not reviewed.get():
                messagebox.showinfo("Review required", "Preview the video and verify the upload details first.", parent=dialog)
                return
            updated = {**meta, "title": title.get(), "description": description.get("1.0", "end").strip(),
                       "tags": [t.strip() for t in tags.get().split(",") if t.strip()]}
            from .upload_manager import validate_metadata, upload_youtube
            try:
                validate_metadata(updated)
            except ValueError as error:
                messagebox.showerror("Upload details", str(error), parent=dialog)
                return
            selected_privacy = privacy.get()
            selected_kids, selected_synthetic = kids.get(), synthetic.get()
            result = {**record["result"], "metadata": updated}
            self.database.update(record["id"], result=result)
            (Path(result["folder"]) / "metadata.json").write_text(json.dumps(updated, indent=2), encoding="utf-8")
            dialog.destroy()
            self.show("Upload Queue")
            self.background(lambda: upload_youtube(self.database, self.store, record["id"], updated,
                selected_privacy, selected_kids, selected_synthetic,
                progress=lambda p,m: self.jobs.events.put((record["id"], p, m))),
                lambda url: messagebox.showinfo("Uploaded", url + "\nCheck processing and visibility in YouTube Studio.", parent=self))
        ttk.Button(frame, text="Upload this video", style="Accent.TButton", command=upload).pack(anchor="w", pady=10)

    def resolve_upload(self):
        record = self.selected_video()
        if not record or record["upload_state"] != "unknown":
            messagebox.showinfo("Upload recovery", "Choose a video whose YouTube upload state is unknown.", parent=self)
            return
        webbrowser.open("https://studio.youtube.com")
        if messagebox.askyesno("Check YouTube Studio first", "Only continue after confirming that this video is absent from YouTube Studio.\n\nHave you checked and confirmed the video was NOT uploaded?", parent=self):
            self.database.update(record["id"], upload_state="failed")
            self.database.record_upload(record["id"], "manually_checked", message="User confirmed video absent from Studio")
            self.refresh()

    def on_close(self):
        if self.jobs.cancels or self.operations:
            if not messagebox.askokcancel("Work is in progress", "Close the app? Rendering will be cancelled. An upload in progress may have an uncertain outcome; check YouTube Studio before retrying.", parent=self):
                return
        self.jobs.close()
        self.destroy()
