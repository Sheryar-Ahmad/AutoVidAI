import os
import json
from cryptography.fernet import Fernet
from loguru import logger
import sys

sys.path.append(os.path.dirname(os.path.dirname(__file__)))
from database.db_manager import save_setting, get_setting, get_all_settings

# ─── KEY FILE PATH ────────────────────────────────────────────────────────────
KEY_FILE = os.path.join(os.path.dirname(os.path.dirname(__file__)), "config", "secret.key")


def get_or_create_encryption_key():
    """Get existing encryption key or create a new one."""
    if os.path.exists(KEY_FILE):
        with open(KEY_FILE, "rb") as f:
            return f.read()
    else:
        key = Fernet.generate_key()
        with open(KEY_FILE, "wb") as f:
            f.write(key)
        logger.info("New encryption key created.")
        return key


def encrypt_value(value):
    """Encrypt a string value."""
    key = get_or_create_encryption_key()
    f = Fernet(key)
    return f.encrypt(value.encode()).decode()


def decrypt_value(encrypted_value):
    """Decrypt an encrypted string value."""
    try:
        key = get_or_create_encryption_key()
        f = Fernet(key)
        return f.decrypt(encrypted_value.encode()).decode()
    except Exception as e:
        logger.error(f"Decryption failed: {e}")
        return ""


# ─── SAVE AND GET API KEYS ────────────────────────────────────────────────────

def save_api_key(key_name, key_value):
    """Save an API key with encryption."""
    if not key_value or key_value.strip() == "":
        logger.warning(f"Empty value for {key_name}, not saving.")
        return False
    encrypted = encrypt_value(key_value.strip())
    save_setting(key_name, encrypted, is_encrypted=True)
    logger.info(f"API key saved: {key_name}")
    return True


def get_api_key(key_name):
    """Get a decrypted API key."""
    value, is_encrypted = get_setting(key_name)
    if value is None:
        return ""
    if is_encrypted:
        return decrypt_value(value)
    return value


def save_preference(key_name, value):
    """Save a plain text preference (not encrypted)."""
    save_setting(key_name, str(value), is_encrypted=False)


def get_preference(key_name, default=""):
    """Get a plain text preference."""
    value, _ = get_setting(key_name)
    return value if value is not None else default


# ─── ALL SETTINGS IN ONE GO ───────────────────────────────────────────────────

def save_all_settings(settings_dict):
    """
    Save all settings at once.
    settings_dict = {
        "claude_api_key": "sk-ant-...",
        "elevenlabs_api_key": "...",
        ...
    }
    """
    API_KEYS = [
        "claude_api_key",
        "openai_api_key",
        "elevenlabs_api_key",
        "pexels_api_key",
        "pixabay_api_key",
        "youtube_client_id",
        "youtube_client_secret",
        "captcha_api_key",
        "tiktok_session_cookie",
        "instagram_password",
    ]

    for key, value in settings_dict.items():
        if key in API_KEYS:
            save_api_key(key, value)
        else:
            save_preference(key, value)

    logger.info("All settings saved successfully.")


def get_all_api_keys():
    """Get all API keys decrypted — used by modules."""
    return {
        "claude_api_key":        get_api_key("claude_api_key"),
        "openai_api_key":        get_api_key("openai_api_key"),
        "elevenlabs_api_key":    get_api_key("elevenlabs_api_key"),
        "pexels_api_key":        get_api_key("pexels_api_key"),
        "pixabay_api_key":       get_api_key("pixabay_api_key"),
        "youtube_client_id":     get_api_key("youtube_client_id"),
        "youtube_client_secret": get_api_key("youtube_client_secret"),
        "captcha_api_key":       get_api_key("captcha_api_key"),
        "tiktok_session_cookie": get_api_key("tiktok_session_cookie"),
        "instagram_password":    get_api_key("instagram_password"),
    }


def get_all_preferences():
    """Get all non-sensitive preferences."""
    return {
        "default_video_length":  get_preference("default_video_length", "5"),
        "default_voice":         get_preference("default_voice", "V001"),
        "output_folder":         get_preference("output_folder",
                                   os.path.join(os.path.dirname(
                                   os.path.dirname(__file__)), "output")),
        "auto_upload":           get_preference("auto_upload", "False"),
        "add_subtitles":         get_preference("add_subtitles", "True"),
        "music_volume":          get_preference("music_volume", "15"),
        "subtitle_font_size":    get_preference("subtitle_font_size", "52"),
        "subtitle_color":        get_preference("subtitle_color", "white"),
        "instagram_username":    get_preference("instagram_username", ""),
    }


# ─── TEST CONNECTION FUNCTIONS ────────────────────────────────────────────────

def test_claude_api():
    """Test if Claude API key is valid."""
    try:
        import anthropic
        key = get_api_key("claude_api_key")
        if not key:
            return False, "No API key saved"
        client = anthropic.Anthropic(api_key=key)
        client.messages.create(
            model="claude-3-haiku-20240307",
            max_tokens=10,
            messages=[{"role": "user", "content": "Hi"}]
        )
        return True, "Connected successfully!"
    except Exception as e:
        return False, str(e)


def test_elevenlabs_api():
    """Test if ElevenLabs API key is valid."""
    try:
        import requests
        key = get_api_key("elevenlabs_api_key")
        if not key:
            return False, "No API key saved"
        response = requests.get(
            "https://api.elevenlabs.io/v1/user",
            headers={"xi-api-key": key},
            timeout=10
        )
        if response.status_code == 200:
            return True, "Connected successfully!"
        return False, f"Invalid key (status {response.status_code})"
    except Exception as e:
        return False, str(e)


def test_pexels_api():
    """Test if Pexels API key is valid."""
    try:
        import requests
        key = get_api_key("pexels_api_key")
        if not key:
            return False, "No API key saved"
        response = requests.get(
            "https://api.pexels.com/v1/search?query=nature&per_page=1",
            headers={"Authorization": key},
            timeout=10
        )
        if response.status_code == 200:
            return True, "Connected successfully!"
        return False, f"Invalid key (status {response.status_code})"
    except Exception as e:
        return False, str(e)


# ─── RUN IF EXECUTED DIRECTLY ─────────────────────────────────────────────────
if __name__ == "__main__":
    print("Testing Settings Manager...")
    save_preference("default_video_length", "5")
    save_preference("add_subtitles", "True")
    val = get_preference("default_video_length")
    print(f"✅ Preference saved and retrieved: default_video_length = {val}")

    save_api_key("test_key", "my-secret-api-key-123")
    retrieved = get_api_key("test_key")
    print(f"✅ Encrypted key saved and decrypted: {retrieved}")
    print("✅ Settings Manager working perfectly!")