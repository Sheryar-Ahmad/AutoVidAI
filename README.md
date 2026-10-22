# AutoVidAI

**Create narrated videos on your laptop, review the result, and upload to YouTube when you are ready.**

AutoVidAI is a Windows desktop app that turns a written script into a video with narration, visuals, and captions. It uses local tools and optional free services. There are no paid API providers, subscriptions, or payment forms in the app.

**Try the sample first. No YouTube, Instagram, Google account, or API key is needed to test local video creation.**

![A frame from the backup explainer created with AutoVidAI](docs/assets/sample-preview.png)

*An actual sample export using original text cards, offline Windows narration, and burned-in captions. Stock footage is optional.*

## Contents

- [Features and current support](#features-and-current-support)
- [Install and open the app](#install-and-open-the-app)
- [Test the sample without accounts](#test-the-sample-without-accounts)
- [Create your own video](#create-your-own-video)
- [Find your finished files](#find-your-finished-files)
- [Understand the screens](#understand-the-screens)
- [Choose a voice](#choose-a-voice)
- [Optional local AI](#optional-local-ai)
- [Optional free footage and topic ideas](#optional-free-footage-and-topic-ideas)
- [Connect YouTube when ready](#connect-youtube-when-ready)
- [Instagram TikTok and Gmail](#instagram-tiktok-and-gmail)
- [Costs and income expectations](#costs-and-income-expectations)
- [Privacy and saved data](#privacy-and-saved-data)
- [Troubleshooting](#troubleshooting)
- [Current limits](#current-limits)
- [Project structure and development](#project-structure-and-development)

## Features and current support

| Feature | What it does |
| --- | --- |
| Script editor | Lets you write or paste the words the narrator will say. |
| Optional local AI | Drafts scripts with an AI model running on your own laptop. |
| Offline narration | Uses an installed Windows voice without an account or API key. |
| Your own visuals | Accepts images and video clips you have permission to publish. |
| Optional Pexels footage | Fetches stock clips using your free Pexels API key and saves credits. |
| Original text cards | Creates a video even without footage or a stock account. |
| 1080p export | Produces landscape 1920 x 1080 or vertical 1080 x 1920 video. |
| Captions | Shows narration on screen and saves separate subtitle files. |
| Background music | Mixes a music file you choose at 15% volume. |
| Job and video history | Records progress, completed files, failures, and upload attempts. |
| YouTube integration | Uses official Google authorization to upload a reviewed video. |
| Scene planning | Connects each narration shot with a specific image, clip, or built-in animation. |
| Original drone animation | Explains thrust, tilt, internal parts, and feedback with a built-in technical diagram. |

Exports are MP4 files with H.264 video, AAC audio, and 30 frames per second. This is a working first desktop version; [current limits](#current-limits) describe the features that still need work.

## Install and open the app

### What you need

- Windows 10 or Windows 11 and **Python 3.11 or newer**.
- An installed Windows text-to-speech voice for offline narration.
- Internet for dependency installation and any optional online features.
- Free storage for temporary assets and completed videos. The renderer checks for at least 1 GB before starting; longer projects can need more.
- A computer capable of rendering 1080p video. Local AI needs additional memory and disk space. An NVIDIA graphics card is not required for the normal workflow.

Windows is the main supported platform. Complete macOS and Linux desktop workflows have not been validated.

### Step 1: Get the project

If it is already on your laptop, open its folder and skip to step 2. Otherwise, download and extract the ZIP from this repository's **Code** menu, or use Git:

```powershell
git clone https://github.com/Sheryar-Ahmad/AutoVidAI.git
cd AutoVidAI
```

### Step 2: Install Python

Download Python from [python.org](https://www.python.org/downloads/). Enable **Add Python to PATH** during installation, then open a new terminal. To check it:

```powershell
python --version
```

### Step 3: Run setup once

Double-click **`setup.bat`** in the project folder. Keep its window open while packages install.

Setup creates a `.venv` folder for this project's Python packages, installs desktop and optional YouTube / Edge speech dependencies, and initializes the history database. FFmpeg, which encodes the video, comes through the `imageio-ffmpeg` package.

Setup does not connect accounts, upload videos, change your system PATH, or download a large AI model. No payment details are needed.

### Step 4: Launch

Double-click **`start.bat`**. Use this file whenever you want to open AutoVidAI.

If you prefer a terminal, run these commands from the project folder:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-desktop.txt -r requirements-optional.txt
.\.venv\Scripts\python.exe main.py
```

The desktop uses `requirements-desktop.txt`. The older root `requirements.txt` belongs to a separate API prototype.

## Test the sample without accounts

The sample explains **protecting important files with the 3-2-1 backup rule**: three copies, two storage types, and one copy elsewhere. It includes an original educational narration and CISA reference links.

1. Open the app with `start.bat`.
2. Select **Create Video** in the sidebar.
3. Click **Load sample**.
4. Read the narration and open **Research & sources** to see its references.
5. Leave Pexels stock footage turned off. The app will create its own text cards.
6. Check the box confirming that you reviewed the facts and media rights.
7. Click **Review & create**, check the summary, and confirm.
8. Wait for the progress message to say the video is ready.
9. Open **My Videos**, select the completed video, and click **Preview**.

The tested Windows voice produced a video about **2 minutes 12 seconds long**. Other voices can produce different durations. This describes the finished video's length, not how long your laptop will take to render it.

Check the voice, subtitles, picture quality, output files, and controls. **Creating a video does not upload it.** The generated MP4 stays on your laptop; a fresh GitHub download recreates it with Load sample.

## Create your own video

### Try the animated engineering sample

In Create Video, select **How drones fly** in the sample dropdown, then click **Load sample**. It sets up a six-scene vertical explainer with original animated drone geometry, spinning rotors, thrust arrows, a tilt demonstration, an internal-parts view, and a feedback diagram. Review its narration and sources, then create and preview it normally. No extra packages, GPU, AI model, account, or paid API are required.

This is a stylized technical animation specifically made for the drone topic. It is not a general text-to-video generator or a promise of photorealistic animation for every subject. Keep six narration paragraphs if editing this preset so each one still corresponds to its visual scene.

### Choose a visual mode and plan each shot

| Visual mode | Behavior |
| --- | --- |
| **Footage & cards** | The original workflow, with narration scenes of up to 45 words. |
| **Fast visual explainer** | Shorter scenes of up to 22 words, five-word caption groups, and higher portrait captions to leave room for platform controls. Optional Pexels search uses each scene's keywords, with at most eight distinct queries per render. A search query is a suggestion, not a guarantee of the right footage. |
| **Animated drone explainer** | Six topic-specific original animated scenes. Other subjects need their own assets or animation templates. |

Open **Scene plan** and click **Refresh scene plan** to review the narration and visual suggestion for each shot. In footage modes, select a row and use **Assign selected shot's media** to connect a particular local image or clip to that narration. These assignments take priority over stock search and the general media list. Editing the script clears assignments; refresh the plan and review it again. The exported `storyboard.json` records the shot plan and selected visuals; it is not a self-contained editable project with all source media.

The **How it works** script style asks local AI for a question hook, main parts, causal steps, an everyday comparison, and a useful takeaway. Target lengths include 30 and 60 seconds. Facts and the suitability of each visual still need review.

### Topic and settings

Enter a focused topic or question. For example: "How can students organize a weekly study plan?" Choose the style, language, and format:

- **Landscape 16:9** creates a wide video.
- **Vertical 9:16** creates a portrait video suitable for manual short-video posting.
- **Target minutes** guides the optional AI draft. The actual duration follows your narration and voice; short scripts are not stretched to fill the target time.

### Narration

In **Narration script**, write or paste the words you want spoken. The app accepts **5 to 1,800 words**. Use clear sentences and short paragraphs. The word counter shows an approximate duration.

After optional Ollama setup, **Draft with local AI** can generate a draft. Review it and add your own explanations before rendering.

### Research

In **Research & sources**, add verified facts, notes, and useful reference links. Notes can guide local AI generation and are saved with the export. The app does not automatically fact-check the script or read every linked page.

### Visuals and music

Open **Visuals & music**:

| Choice | How to use it |
| --- | --- |
| Your images / clips | Add MP4, MOV, MKV, PNG, JPG, JPEG, or WEBP files. |
| Pexels footage | Enable it after entering a free Pexels key in Settings. Add relevant search terms if you want. |
| Original cards | Leave footage options empty to generate text cards from the narration and topic. |
| Background music | Choose your own MP3, WAV, M4A, or OGG file, or leave music off. |

Use media and music you have permission to publish. Availability online does not by itself give publishing rights. Clips may repeat to cover the narration, and visuals are cropped to fill the chosen format.

### Review and create

Choose and preview your voice in **Settings**. Return to Create Video, check the narration and media, and tick the review box. Leave **Burn in captions** enabled to show subtitles in the MP4.

Click **Review & create**. The app generates narration, prepares scenes, encodes the video, adds captions and audio, and saves the result. Jobs run one at a time to limit memory use.

**Cancel active render** requests cancellation. The app checks between speech chunks and during encoding, so an active speech chunk may finish first. Preview the finished video before publishing.

## Find your finished files

In **My Videos**, select a completed video and click **Open folder**. Each export gets a folder such as `data/output/video_00001/`.

| File | Purpose |
| --- | --- |
| `video.mp4` | The finished video to watch or upload. |
| `narration.wav` | Narration audio by itself. |
| `thumbnail.png` | A title image to review and upload manually. |
| `script.txt` | A copy of the narration. |
| `metadata.json` | Suggested title, description, tags, and category. |
| `credits.json` | Research sources, stock credits, selected media paths, and timing notes. |
| `captions.srt` | A separate subtitle file for compatible players and platforms. |
| `captions.ass` | Styled subtitles used when burning captions into the video. |
| `storyboard.json` | Narration, visual intent, selected media, and measured duration for each shot. |

Generated videos are excluded from Git. Back up the exports you want to keep.

## Understand the screens

| Screen | What you do there |
| --- | --- |
| **Dashboard** | Check real counts of created videos, YouTube uploads, active jobs, and recent activity. |
| **Create Video** | Choose a topic, edit narration, add sources and media, review, and render. |
| **Trending Topics** | Fetch source-labeled topic ideas and send a selection to the creator. |
| **My Videos** | Preview files, open folders, upload to YouTube, or export a vertical crop. |
| **Upload Queue** | Read job status and upload attempts. Uploads are started from My Videos. |
| **Settings** | Select voices and the local model, enter optional keys, and authorize YouTube. |
| **Help & Guide** | Read built-in setup, publishing, and recovery instructions. |

## Choose a voice

**Windows narration is the default.** It uses installed voices offline, without an account or key. In Settings, choose an installed Windows voice, save, and click **Preview voice**. An empty voice selection uses the Windows default.

For another language, install a suitable Windows voice through Windows language settings and select it in the app. Selecting a script language does not install a matching voice.

**Edge speech is optional.** Choose provider `edge` and an available voice ID, such as `en-US-AriaNeural`. It requires internet and sends narration to Microsoft's online speech service. Review service availability and usage terms for your intended use. There is no automatic switch to a paid speech provider.

## Optional local AI

You can always write or paste a script without AI setup. To generate drafts on your laptop:

1. Install [Ollama](https://ollama.com/).
2. Download the default local model in PowerShell:

   ```powershell
   ollama pull qwen2.5:3b
   ```

3. Keep Ollama running. Use `ollama serve` if its local server is not already running.
4. In AutoVidAI Settings, select `qwen2.5:3b` and use **Test local AI**.
5. Enter a topic and research notes, then choose **Draft with local AI**.
6. Edit and verify the draft before rendering.

Model downloads can be several GB, and generation speed depends on your hardware. Another installed local model can be selected; check its license and resource needs. AutoVidAI calls `http://127.0.0.1:11434`, rejects model names ending in `cloud`, and has no paid cloud script-provider fallback. See [Ollama's official quickstart](https://docs.ollama.com/quickstart).

## Optional free footage and topic ideas

### Pexels footage

Get a free key from [Pexels API](https://www.pexels.com/api/). Enter it in **Settings > Free Pexels API key**, save, and click **Test Pexels**. Enable footage in **Create Video > Visuals & music**.

Pexels has request limits. If fetching fails, rendering can continue with local media or original cards. Credits are saved with the export and added to its suggested description. Read the [API documentation](https://www.pexels.com/api/documentation/) and [content license](https://www.pexels.com/license/).

### Topic discovery

Open Trending Topics and click **Fetch current topics**. With a YouTube API key, the app requests regional most-popular videos. The region defaults to `PK`; other examples are `US` and `GB`. Without that key, it requests the r/Documentaries hot RSS feed.

Results identify their source and are cached for six hours. Sources can block requests or be unavailable; you can enter a topic yourself at any time. These are research ideas, not a prediction of views or permission to copy source videos.

## Connect YouTube when ready

You can finish testing the local app before doing any of this.

### Authorize your account

1. Sign in to [Google Cloud Console](https://console.cloud.google.com/) and create a project.
2. Enable **YouTube Data API v3**.
3. Configure the OAuth consent screen. While testing, add your Google account as a test user.
4. Create an **OAuth client ID** with application type **Desktop app**.
5. Download its JSON credentials file and keep it private.
6. In AutoVidAI Settings, browse to that file beside **Google Desktop OAuth JSON**, then save.
7. Click **Connect YouTube** and complete Google's sign-in and authorization in your browser.

OAuth means you approve access through Google instead of giving the app your account password. The upload permission is `youtube.upload`. The optional API key for topic discovery is separate: a key alone does not authorize uploading to your channel.

### Upload a reviewed video

1. In My Videos, select a completed video and preview it.
2. Click **Upload to YouTube**.
3. Review title, description, tags, visibility, audience, and synthetic-media disclosure.
4. Check the review box and click **Upload this video**.
5. Check YouTube Studio afterward for processing, visibility, and account notices.

Visibility defaults to **private**. Uploads use resumable chunks and record attempts and successful video IDs. Google applies current quota, account, and project rules; check actual quota in Cloud Console rather than old upload-count estimates.

If an upload outcome is **unknown**, check YouTube Studio before trying again. A lost connection can leave the app unsure whether YouTube accepted the video. Use **Check / resolve an uncertain upload** only after checking the channel to avoid duplicates.

Reconnect if Google authorization expires. **Disconnect locally** removes the local token; revoke application access in Google Account security settings to remove authorization at Google too.

Read [Google's upload guide](https://developers.google.com/youtube/data/guides/uploading_a_video) and [current upload method reference](https://developers.google.com/youtube/data/reference/rest/v3/videos/insert). Development tests simulate uploading; they have not authorized the owner's account or published a real video.

## Instagram TikTok and Gmail

| Service | Current support |
| --- | --- |
| YouTube | Official Google authorization and upload implementation; you must connect your account. |
| Instagram | Create a vertical MP4 and post manually with Instagram's official tools. Automatic connection and posting are not implemented. |
| TikTok | Create a vertical MP4 and post manually with TikTok's official tools. Automatic posting is not implemented. |
| Gmail | A Google/Gmail account can authorize YouTube. Reading or sending Gmail messages is not implemented or needed for video creation. |

Choose **Vertical 9:16** before rendering portrait content. **My Videos > Export vertical** can center-crop a wide export, but may cut off captions and other edge content. Creating vertically from the start gives a better result.

## Costs and income expectations

The app uses no paid script, narration, or CAPTCHA API. Local editing and installed Windows narration need no service quota. Optional Pexels access has free-service limits, and YouTube uses Google's quota system. Your laptop, electricity, internet, and storage remain your responsibility.

AutoVidAI helps create and publish videos. It does not provide viewers, approve monetization, or guarantee income. YouTube requires original, authentic content; repetitive or mass-produced uploads can be ineligible. Read [YouTube's monetization policy](https://support.google.com/youtube/answer/1311392).

Start with a specific question, add your own examples, verify facts, and improve the video after watching it. A finished MP4 is the start of publishing work, not proof that a channel will earn money.

## Privacy and saved data

| Location | What is stored |
| --- | --- |
| `data/output/` | Finished videos and related files. |
| `data/autovid.db` | Video records, job status, topic cache, and upload history. |
| `data/config/settings.json` | Preferences and encrypted API keys / OAuth token. |
| `data/config/encryption.key` | The local key used to decrypt saved credentials. |
| `data/temp/` | Temporary render assets and voice previews. |
| `data/logs/` | Logs for diagnosing problems. |

Credentials are Fernet-encrypted, but the key is stored on the same computer. Someone who can read both files can decrypt them. Protect your Windows account; do not share or commit the private configuration directory or Google credential JSON.

Local Windows narration and editing do not send the script to an online AI service. Optional Edge speech receives narration text, Pexels receives stock search terms, and topic discovery contacts its source. YouTube receives the video and metadata you choose to upload.

To use another data folder, set `AUTOVID_HOME` before launching. Use that same setting on future launches:

```powershell
$env:AUTOVID_HOME = 'D:\AutoVidAIData'
.\.venv\Scripts\python.exe main.py
```

Unfinished jobs are marked interrupted after an unexpected close and must be resubmitted. **Editor text is not autosaved**; keep a separate copy of narration you want to preserve.

## Troubleshooting

| Problem | What to try |
| --- | --- |
| `python` is not recognized | Install Python 3.11+, enable Add Python to PATH, and open a new terminal. |
| Launcher asks for setup | Run `setup.bat` in the same project folder. |
| Setup stops | Keep the error window open, check internet, and retry. Save the complete error if you need help. |
| Missing Python package | Run setup again and launch with `start.bat` to use the project environment. |
| Narration fails | Select an installed Windows voice in Settings, save, and preview it. Check its language. |
| Edge voice fails | Check internet and voice ID, or choose offline Windows narration. |
| Local AI is unavailable | Start Ollama, install the selected model, and test it. You can paste a script instead. |
| Pexels rejects a key or reaches quota | Test the key, wait for quota to reset, or use local media / cards. |
| Topic fetching fails | Enter your own topic or configure a YouTube API key; sources can block requests. |
| Video is shorter than expected | Duration follows narration. Add useful script detail; target minutes guide AI drafting only. |
| Rendering is slow | Try a shorter script and close other heavy applications. Jobs run one at a time. |
| A media file causes an encoding error | Try a known-good MP4 or image, or test with original cards. |
| Captions are slightly early or late | Within-scene word timing is estimated. Review the video and SRT before publishing. |
| Vertical crop cuts off text | Create the video in Vertical 9:16 from the start. |
| YouTube authorization fails | Check the Desktop OAuth JSON, enabled API, consent screen, and test-user account. Reconnect if expired. |
| Upload outcome is unknown | Check YouTube Studio before recovery or retry. |
| Job is interrupted after restarting | Resubmit it using saved narration; automatic render resume is not implemented. |

For a bug report, include the action and full error message. Remove API keys, tokens, account details, and private file contents before sharing.

## Current limits

See [detailed build status](docs/DESKTOP_BUILD.md) for how this version maps to the original requirements.

- Factual verification, creative editing, and final publishing review remain manual.
- General footage modes use title artwork and fades through black. The built-in drone preset adds topic-specific procedural animation. Arbitrary photorealistic 3D generation, character stories, animated intros, subscribe outros, and overlapping crossfades are not implemented.
- Caption scene boundaries use measured audio; word timing is estimated. Whisper transcription is not integrated.
- Media sources are local files and optional Pexels video search. Pixabay, Wikimedia, NASA, and automatic music downloads are not integrated.
- Thumbnail artwork is exported locally; automatic thumbnail upload is not implemented.
- Automatic social posting, CAPTCHA solving, scheduled publishing, live channel analytics, and revenue tracking are not implemented.
- Editor text is not autosaved, and interrupted jobs must be resubmitted.
- The legacy FastAPI prototype is unfinished and is not needed for the desktop app.

## Project structure and development

```text
AutoVidAI/
|-- main.py                     Desktop entry point
|-- setup.bat                   First-time Windows setup
|-- start.bat                   Windows launcher
|-- requirements-desktop.txt    Desktop dependencies
|-- requirements-optional.txt   YouTube and Edge speech dependencies
|-- autovid_ai/
|   |-- gui.py                  Desktop screens and actions
|   |-- pipeline.py             Background render jobs and progress
|   |-- database.py             SQLite history and upload records
|   |-- settings.py             Preferences and credential encryption
|   |-- paths.py                Application data location
|   |-- script_generator.py     Local AI and original sample
|   |-- voice_engine.py         Narration providers
|   |-- tts_windows.ps1         Windows speech helper
|   |-- media_fetcher.py        Optional Pexels downloads
|   |-- video_editor.py         FFmpeg rendering and artwork
|   |-- subtitle_engine.py      Caption timing and files
|   |-- trend_engine.py         Topic discovery and caching
|   |-- upload_manager.py       Official YouTube integration
|   `-- cli.py                  Command-line rendering
|-- tests/test_desktop.py       Desktop checks and integration tests
|-- docs/DESKTOP_BUILD.md       Implemented features and gaps
|-- docs/assets/                Public documentation images
|-- data/                      Generated local data, excluded from Git
`-- src/                       Separate legacy API prototype
```

### Run checks

```powershell
.\.venv\Scripts\python.exe -m pip install pytest
.\.venv\Scripts\python.exe -m pytest tests/test_desktop.py -q
.\.venv\Scripts\python.exe -m compileall -q autovid_ai main.py
```

The current suite contains **32 checks**, which passed on the development laptop. It covers validation, encrypted settings, interruption recovery, cancellation, caption boundaries, GUI initialization and scrolling, local AI routing, scene planning, media assignments, actual animation encoding, and simulated YouTube outcomes / duplicate prevention. Integration checks generate real offline Windows speech and encode / decode real video with captions.

Tests do not publish real videos. Live Pexels and authenticated YouTube behavior need the owner's credentials. Some checks require Windows speech or a graphical display. Target `tests/test_desktop.py`; the root `test_api.py` is an older live-server script.

### Command-line rendering

Close the desktop app before running a command-line job against the same data folder.

```powershell
# Create the sample locally. Nothing is uploaded.
.\.venv\Scripts\python.exe -m autovid_ai.cli --demo

# Render your reviewed UTF-8 narration file.
.\.venv\Scripts\python.exe -m autovid_ai.cli --script my_script.txt --topic "My useful explanation"

# Create the sample in portrait format.
.\.venv\Scripts\python.exe -m autovid_ai.cli --demo --portrait

# Create the original animated drone explainer.
.\.venv\Scripts\python.exe -m autovid_ai.cli --drone-demo
```

### Legacy API and Git hygiene

The original `src/`, root `requirements.txt`, API test script, and Docker setup belong to the earlier API prototype. They need separate repair and authentication review before deployment. Launch the desktop through `main.py` or `start.bat`.

Keep `.env`, generated data, virtual environments, credential JSON, logs, and Python caches out of commits. Removing a tracked secret from the current version does not erase older Git history; rotate any real credentials published in the past.
