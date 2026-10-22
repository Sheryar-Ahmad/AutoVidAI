"""Encrypt API keys and OAuth tokens at rest; never log credential values."""

import json
import os
import threading
from cryptography.fernet import Fernet
from .paths import DATA, initialize

DEFAULTS = {
    "model": "qwen2.5:3b", "voice_provider": "windows", "voice": "",
    "edge_voice": "en-US-AriaNeural", "pexels_key": "", "youtube_api_key": "",
    "client_secrets": "", "region": "PK", "speech_rate": 0,
}
SECRET_KEYS = {"pexels_key", "youtube_api_key", "youtube_token"}
LOCK = threading.RLock()


class Settings:
    def __init__(self, folder=None):
        initialize()
        self.folder = folder or DATA / "config"
        self.folder.mkdir(parents=True, exist_ok=True)
        self.path = self.folder / "settings.json"
        key_path = self.folder / "encryption.key"
        if not key_path.exists():
            key_path.write_bytes(Fernet.generate_key())
            os.chmod(key_path, 0o600)
        self.cipher = Fernet(key_path.read_bytes())

    def load(self):
        settings = dict(DEFAULTS)
        if self.path.exists():
            stored = json.loads(self.path.read_text(encoding="utf-8"))
            for key, value in stored.items():
                if key in SECRET_KEYS and value:
                    value = self.cipher.decrypt(value.encode()).decode()
                settings[key] = value
        return settings

    def save(self, values):
        with LOCK:
            self._save(values)

    def _save(self, values):
        stored = self.load()
        stored.update(values)
        for key in SECRET_KEYS:
            if stored.get(key):
                stored[key] = self.cipher.encrypt(stored[key].encode()).decode()
        temp = self.path.with_suffix(".tmp")
        temp.write_text(json.dumps(stored, indent=2), encoding="utf-8")
        os.chmod(temp, 0o600)
        temp.replace(self.path)
