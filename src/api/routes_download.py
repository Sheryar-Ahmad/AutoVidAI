from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
import os
import json

router = APIRouter()

@router.get("/storage/download/{filename}")
def download_file(filename: str, user: str = "default"):
    metadata_path = os.path.join("storage", "metadata.json")
    if not os.path.exists(metadata_path):
        raise HTTPException(status_code=404, detail="No metadata found")

    with open(metadata_path, "r") as f:
        data = json.load(f)

    # Find file record
    record = next((r for r in data if r["filename"] == filename and r["user"] == user), None)
    if not record:
        raise HTTPException(status_code=404, detail="File not found")

    filepath = record["path"]
    if not os.path.exists(filepath):
        raise HTTPException(status_code=404, detail="File missing on disk")

    return FileResponse(path=filepath, filename=record["original_name"], media_type="application/octet-stream")
