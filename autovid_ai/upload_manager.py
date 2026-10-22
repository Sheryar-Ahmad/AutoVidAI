"""Official YouTube OAuth uploads. No paid services or social login passwords."""

import json
from pathlib import Path
import time

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]


def credentials(settings_store, authorize=False):
    try:
        from google.oauth2.credentials import Credentials
        from google.auth.transport.requests import Request
        from google_auth_oauthlib.flow import InstalledAppFlow
    except ImportError as error:
        raise RuntimeError("Install requirements-optional.txt to enable YouTube OAuth.") from error
    settings = settings_store.load()
    saved = settings.get("youtube_token")
    creds = Credentials.from_authorized_user_info(json.loads(saved), SCOPES) if saved else None
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
    if not creds or not creds.valid:
        if not authorize:
            raise RuntimeError("Connect your YouTube account in Settings first.")
        path = Path(settings.get("client_secrets", ""))
        if not path.is_file():
            raise ValueError("Choose the Google Desktop OAuth client JSON file in Settings first.")
        flow = InstalledAppFlow.from_client_secrets_file(str(path), SCOPES)
        creds = flow.run_local_server(host="localhost", port=0, timeout_seconds=180,
                                      authorization_prompt_message="Complete YouTube authorization in your browser.")
    settings_store.save({"youtube_token": creds.to_json()})
    return creds


def validate_metadata(metadata):
    title = str(metadata.get("title", "")).strip()
    description = str(metadata.get("description", ""))
    tags = metadata.get("tags", [])
    if not title or len(title) > 100 or any(c in title for c in "<>"):
        raise ValueError("YouTube title must be 1–100 characters without angle brackets")
    if len(description) > 5000 or any(c in description for c in "<>"):
        raise ValueError("YouTube description must be under 5,000 characters without angle brackets")
    if not isinstance(tags, list) or any(not isinstance(t, str) for t in tags):
        raise ValueError("Tags must be a list of text strings")
    if sum(len(t) + (2 if ' ' in t else 0) for t in tags) + max(0, len(tags)-1) > 500:
        raise ValueError("YouTube tags exceed the 500-character limit")
    return {"title": title, "description": description, "tags": tags,
            "categoryId": str(metadata.get("category_id", "27"))}


def upload_youtube(database, settings_store, video_id, metadata, privacy="private", made_for_kids=False,
                   synthetic=False, progress=lambda p, m: None):
    """Resume chunks in-session; unknown outcomes require checking Studio, not blind retries."""
    if privacy not in {"private", "unlisted", "public"}:
        raise ValueError("Invalid privacy selection")
    snippet = validate_metadata(metadata)
    record = database.get(video_id)
    path = Path(record["result"].get("video", ""))
    if not path.is_file() or path.suffix.lower() != ".mp4":
        raise ValueError("The finished MP4 could not be found")
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload
    from googleapiclient.errors import HttpError
    from google_auth_httplib2 import AuthorizedHttp
    import httplib2
    creds = credentials(settings_store)
    database.claim_upload(video_id)
    attempted = False
    try:
        transport = AuthorizedHttp(creds, http=httplib2.Http(timeout=60))
        with build("youtube", "v3", http=transport, cache_discovery=False) as youtube:
            request = youtube.videos().insert(part="snippet,status", body={
                "snippet": snippet,
                "status": {"privacyStatus": privacy, "selfDeclaredMadeForKids": bool(made_for_kids),
                           "containsSyntheticMedia": bool(synthetic)},
            }, media_body=MediaFileUpload(str(path), chunksize=4 * 1024 * 1024, resumable=True))
            result, retries = None, 0
            while result is None:
                attempted = True
                try:
                    status, result = request.next_chunk(num_retries=0)
                    if status:
                        progress(int(status.progress() * 100), "Uploading to YouTube")
                except HttpError as error:
                    if error.resp.status in (429, 500, 502, 503, 504) and retries < 4:
                        retries += 1
                        progress(0, f"YouTube temporarily busy; retry {retries}/4")
                        time.sleep(2 ** retries)
                    else:
                        raise
            youtube_id = result["id"]
            url = "https://www.youtube.com/watch?v=" + youtube_id
            database.update(video_id, youtube_id=youtube_id, status="uploaded", upload_state="uploaded")
            database.record_upload(video_id, "success", url=url)
            progress(100, "Uploaded: " + url)
            return url
    except Exception as error:
        # The server may have accepted an upload before the connection was lost.
        definite_failure = isinstance(error, HttpError) and error.resp.status in (400, 401, 403, 404)
        state = "failed" if definite_failure or not attempted else "unknown"
        message = (f"YouTube HTTP {error.resp.status}. Check account permissions and quota."
                   if isinstance(error, HttpError) else "Upload did not finish normally. Check YouTube Studio before retrying.")
        database.update(video_id, upload_state=state)
        database.record_upload(video_id, state, message=message)
        raise RuntimeError(message) from error
