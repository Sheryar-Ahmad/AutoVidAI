import os
import json
import hashlib
from datetime import datetime
import logging

# Configure structured logging
logging.basicConfig(
    filename="storage/storage.log",
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s"
)

class StorageService:
    def __init__(self, base_dir="storage", metadata_file="storage/metadata.json"):
        os.makedirs(base_dir, exist_ok=True)
        self.base_dir = base_dir
        self.metadata_file = metadata_file
        if not os.path.exists(self.metadata_file):
            with open(self.metadata_file, "w") as f:
                json.dump([], f)

    def _generate_safe_filename(self, filename: str) -> str:
        timestamp = datetime.utcnow().strftime("%Y%m%d%H%M%S")
        file_hash = hashlib.sha256(filename.encode()).hexdigest()[:12]
        name, ext = os.path.splitext(filename)
        return f"{name}_{file_hash}_{timestamp}{ext}"

    def _update_metadata(self, record: dict):
        with open(self.metadata_file, "r+") as f:
            data = json.load(f)
            data.append(record)
            f.seek(0)
            json.dump(data, f, indent=4)

    def _calculate_checksum(self, filepath: str) -> str:
        sha256 = hashlib.sha256()
        with open(filepath, "rb") as f:
            for chunk in iter(lambda: f.read(4096), b""):
                sha256.update(chunk)
        return sha256.hexdigest()

    def store_file(self, filename: str, content: str, user: str = "default"):
        user_dir = os.path.join(self.base_dir, user)
        os.makedirs(user_dir, exist_ok=True)

        safe_filename = self._generate_safe_filename(filename)
        filepath = os.path.join(user_dir, safe_filename)

        try:
            with open(filepath, "w") as f:
                f.write(content)

            checksum = self._calculate_checksum(filepath)

            record = {
                "user": user,
                "filename": safe_filename,
                "original_name": filename,
                "stored_at": datetime.utcnow().isoformat(),
                "path": filepath,
                "checksum": checksum,
                "version": len(os.listdir(user_dir))  # simple versioning
            }
            self._update_metadata(record)

            logging.info(f"Stored file {safe_filename} for user {user} with checksum {checksum}")

            return {
                "filename": safe_filename,
                "status": "stored_locally",
                "path": filepath,
                "checksum": checksum,
                "version": record["version"]
            }
        except Exception as e:
            logging.error(f"Failed to store file {filename} for user {user}: {str(e)}")
            return {"error": str(e), "status": "failed"}

# Wrapper so FastAPI can call storage_service.store()
storage_service = StorageService()

def store(request: dict):
    filename = request.get("filename", "untitled.txt")
    content = request.get("content", "")
    user = request.get("user", "default")
    return storage_service.store_file(filename, content, user)
