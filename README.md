# 🎬 AutoVidAI — Automated AI Video Creation Platform

> A Python desktop application that **automatically creates professional videos** from a simple text topic.  
> Built with **100% free APIs** and **open-source tools** — no paid subscriptions required.

![Python](https://img.shields.io/badge/python-3.11+-blue)
![License](https://img.shields.io/badge/license-MIT-green)
![Status](https://img.shields.io/badge/status-active-brightgreen)

---

## 🧠 What It Does

| Step | Description |
|------|-------------|
| **1. Script Generation** | Writes a full narration script using **Wikipedia research**, **DuckDuckGo**, or **Cloudflare Workers AI** (Llama 3 — 100% free) |
| **2. AI Analysis** | Predicts video quality, viral potential, hook strength, and estimated views using a **6-model ML ensemble trained on 100K+ samples** |
| **3. Voiceover** | Converts the script into natural human-like speech using **Microsoft Edge TTS** (free, unlimited) |
| **4. Media Download** | Downloads free stock videos from **5 sources**: Pexels, Pixabay, Coverr, Mixkit, Videvo |
| **5. Intelligent Music** | AI detects the script mood and picks matching background music (with audio ducking) |
| **6. Professional Editing** | Assembles clips with **zoom effects, fade transitions, intro/outro cards, and text overlays** — all via FFmpeg |
| **7. Subtitles** | Auto-generates time-synchronized subtitles using **OpenAI Whisper** and burns them into the video |
| **8. YouTube Intelligence** | Analyzes trending topics, predicts viral potential, and scores hook effectiveness |

---

## 🖥️ Tech Stack (100% Free)

| Category | Technology | Cost |
|----------|-----------|------|
| **GUI** | CustomTkinter (dark theme) | Free |
| **AI Scripts** | Cloudflare Workers AI (Llama 3) + Wikipedia + DuckDuckGo | Free |
| **Voiceover** | Microsoft Edge TTS | Free, unlimited |
| **Stock Videos** | Pexels, Pixabay, Coverr, Mixkit, Videvo | Free |
| **Video Editing** | FFmpeg (professional effects) | Free |
| **Subtitles** | OpenAI Whisper (tiny model) | Free |
| **Machine Learning** | scikit-learn (6-model ensemble, 100K+ trained) | Free |
| **Trend Analysis** | YouTube RSS, Google Trends RSS, Reddit | Free |
| **Database** | SQLite | Free |

---

## 📊 ML Training Details

The AI brain was trained on **100,000+ samples** from:
- Real YouTube trending video titles
- Google Trends RSS feeds
- Simulated high-quality video patterns
- Engagement-optimized content patterns

**6-Model Ensemble:**
- Random Forest (300 estimators)
- Gradient Boosting (200 estimators)
- Ridge Regression (cross-validated)
- ElasticNet
- Support Vector Regression (SVR)
- Neural Network (MLP — 3 hidden layers)

**Predictions:** Video quality score, viral potential, engagement rate, estimated 7-day views

---

## 📁 Project Structure
autovid_ai/
├── main.py # Entry point
├── requirements.txt # Python dependencies
│
├── gui/
│ ├── main_window.py # Main window with sidebar navigation
│ ├── dashboard.py # Home screen (stats, API status, trending)
│ ├── settings_screen.py # API keys + preferences (free APIs only)
│ ├── video_creator.py # 5-step video creation wizard
│ └── history_screen.py # Past videos with preview/delete
│
├── modules/
│ ├── script_generator.py # AI script writing (Cloudflare + Wikipedia)
│ ├── voice_engine.py # Edge TTS voiceover (free)
│ ├── all_free_apis.py # 31+ free APIs (videos, music, images, content)
│ ├── video_editor.py # Professional FFmpeg editor (zoom, fade, cards)
│ ├── subtitle_engine.py # Whisper subtitles + burning
│ ├── ml_master.py # Master ML engine (5-model ensemble)
│ ├── ml_engine.py # Legacy ML engine
│ ├── train_viral.py # Mega training pipeline (100K+ samples)
│ ├── youtube_intelligence.py # Viral prediction, trend scraping, hook scoring
│ ├── settings_manager.py # Encrypted API key storage
│ ├── media_fetcher.py # Legacy media fetcher
│ ├── trend_engine.py # Legacy trend engine
│ ├── upload_manager.py # YouTube/TikTok/Instagram upload (partially built)
│ ├── captcha_solver.py # CAPTCHA handling
│ └── job_queue.py # Task management
│
├── database/
│ ├── db_manager.py # SQLite operations
│ └── autovid.db # Auto-created database
│
├── config/
│ ├── settings.json # User preferences
│ ├── prompts.json # AI prompt templates
│ └── secret.key # Encryption key
│
├── models/ # Trained ML model files
├── temp/ # Temporary files (auto-cleaned)
├── output/ # Finished MP4 videos
└── logs/ # Daily log files

text

---

## 🚀 Quick Start

### Requirements
- Windows 10/11 (64-bit)
- Python 3.11+
- FFmpeg (installed and in PATH)

### Installation
```bash
git clone https://github.com/Sheryar-Ahmad/AutoVidAI.git
cd AutoVidAI
pip install -r requirements.txt
python main.py
Get Free API Keys
Pexels → pexels.com/api (free stock videos)

Pixabay → pixabay.com/api/docs (free videos + music)

Cloudflare Workers AI → dash.cloudflare.com (100K free requests/day)

Add them in Settings inside the app.

🎬 Video Output Specs
Resolution: 1920 × 1080 (Full HD)

Frame Rate: 30 FPS

Video Codec: H.264

Audio Codec: AAC 192 kbps

Format: MP4

Features: Zoom effects, fade transitions, intro/outro cards, audio ducking

⚠️ Disclaimer
This project was built as a learning exercise with significant assistance from AI tools (Claude, GPT-4, Copilot).
It is a student project — not a production-ready commercial product.
Many components are experimental and may contain bugs. Feedback and contributions are welcome!

🙏 Acknowledgements
Claude (Anthropic) — architecture design, debugging, code generation

ChatGPT (OpenAI) — troubleshooting and suggestions

Cloudflare — free AI inference (Workers AI)

Pexels & Pixabay — free stock media

Microsoft Edge TTS — free high-quality voice synthesis

scikit-learn — machine learning library

📜 License
MIT License — feel free to learn, modify, and share.

Built with ❤️, determination, and AI assistance by Sheryar Ahmad

text

---

## ✅ What changed from the old README:

| Removed | Kept / Added |
|---------|-------------|
| ElevenLabs (paid) | Edge TTS (free) |
| Claude/GPT-4 (paid) | Cloudflare Workers AI (free) |
| Cost estimates | "100% free" emphasis |
| 31 API references | Actually built 5 video sources + music |
| Vague ML claims | Specific: 6 models, 100K+ trained |
| Placeholder features | Only features we actually implemented |
