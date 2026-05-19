from fastapi import APIRouter
from src.services import auth_service, video_service, storage_service

router = APIRouter()

@router.get("/health")
def health():
    return {"status": "ok"}

@router.post("/auth")
def login(data: dict):
    return auth_service.login(data)

@router.post("/video")
def generate_video(data: dict):
    return video_service.generate(data)

@router.post("/storage")
def upload_file(data: dict):
    return storage_service.upload_file(data["filename"], data["content"])

@router.get("/storage/list")
def list_files(limit: int = 10, offset: int = 0):
    return storage_service.list_files(limit, offset)

@router.get("/storage/download/{filename}")
def download_file(filename: str):
    return storage_service.download_file(filename)

@router.delete("/storage/delete/{filename}")
def delete_file(filename: str):
    return storage_service.delete_file(filename)
