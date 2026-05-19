from fastapi import APIRouter, Depends, HTTPException, Query
from src.services.storage_service import storage_service, store
import json
import os
import hashlib

router = APIRouter()

@router.get("/storage/list")
def list_files(
    user: str = "default",
    limit: int = Query(10, ge=1, le=100),
    offset: int = Query(0, ge=0),
    sort_by: str = Query("stored_at", regex="^(stored_at|filename|version)$"),
    order: str = Query("desc", regex="^(asc|desc)$"),
    verify_checksum: bool = False
):
    metadata_path = os.path.join("storage", "metadata.json")
    if not os.path.exists(metadata_path):
        raise HTTPException(status_code=404, detail="No metadata found")

    with open(metadata_path, "r") as f:
        data = json.load(f)

    # Filter by user
    user_files = [record for record in data if record["user"] == user]

    # Sort
    reverse = True if order == "desc" else False
    user_files.sort(key=lambda x: x.get(sort_by, ""), reverse=reverse)

    # Pagination
    paginated = user_files[offset:offset+limit]

    # Optional checksum verification
    if verify_checksum:
        for record in paginated:
            try:
                with open(record["path"], "rb") as file:
                    sha256 = hashlib.sha256(file.read()).hexdigest()
                    record["checksum_valid"] = (sha256 == record["checksum"])
            except Exception:
                record["checksum_valid"] = False

    return {
        "total": len(user_files),
        "limit": limit,
        "offset": offset,
        "files": paginated
    }
