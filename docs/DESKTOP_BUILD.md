# Desktop implementation status

This build follows the video-creation workflow in the owner's AutoVidAI SRD. The owner's explicit free-only requirement takes priority over the paid integrations described in that document. The app is implemented in `autovid_ai/` and launched with root `main.py`; the pre-existing API prototype remains separate.

| SRD area | Implemented behavior | Limits / next setup |
| --- | --- | --- |
| Dashboard and navigation | Seven desktop screens; real created/uploaded/job counts | No estimated views or earnings |
| Settings | Encrypted keys and OAuth token; voice, model, region and credential-file selection | Protect local encryption key with the Windows account |
| Topic discovery | YouTube regional most-popular or Reddit RSS; identified sources and six-hour cache | No unofficial Google Trends integration; external feeds can block requests |
| Script generation | Editable manual scripts; optional local Ollama generation using research notes | Install a local model; fact checking and creative editing remain manual |
| Narration | Installed Windows SAPI voices; optional online Edge speech | Voice/language availability depends on installed voices or online service |
| Media | Local images and clips; optional Pexels videos, credits and license links | No Pixabay, Commons, NASA or automatic music download |
| Editing | 1080p landscape/portrait, H.264/AAC, narration, gentle audio compression/limiting, optional music, title cards, scene fades, short explainer mode | No overlapping crossfades, animated title or subscribe outro |
| Engineering visuals | Six-scene original drone animation; narration-to-shot plan; per-shot local media assignments | Stylized topic-specific geometry; no arbitrary photorealistic text-to-video or cartoon character generation |
| Captions | SRT and styled ASS, burned in with FFmpeg | Scene audio is measured; within-scene word timing is estimated; no Whisper transcription |
| YouTube | Desktop OAuth; reviewed metadata and audience; resumable upload; upload history and duplicate guard | Owner must authorize Google account; live publishing not tested during development; thumbnail file is exported locally |
| TikTok / Instagram | Portrait creation and optional portrait crop for manual posting | No automatic posting, account password or cookie collection |
| Human verification | OAuth completed by user in official browser flow | No paid CAPTCHA solver or anti-detection automation |
| Jobs and database | Single-worker queue, progress, cancellation, local SQLite history, interrupted-state recovery | No scheduled or automatic upload retries; resubmit interrupted renders |
| Installation | Project-local environment; setup/start batch launchers; FFmpeg included through dependency | No system PATH mutation, desktop shortcut, or automatic multi-GB model download |

## Validation

The test suite covers validation, encrypted settings persistence, job recovery, cancellation, failures, caption boundaries, GUI initialization and scrolling, local-only script calls, duplicate-upload prevention, and simulated YouTube success/quota/uncertain outcomes. Integration checks synthesize real offline Windows speech and encode/decode a real 1080p video with burned captions. The end-to-end demo additionally renders the included original backup explainer.

No real upload occurs in automated tests. Pexels and authenticated YouTube account behavior require the owner's credentials and are not represented as live-verified integrations. No income claim is made.
