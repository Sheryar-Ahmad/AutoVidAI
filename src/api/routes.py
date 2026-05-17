from fastapi import APIRouter, HTTPException
from src.services import video_service, auth_service, storage_service

router = APIRouter()

@router.get("/health")
def health_check():
    return {"status": "ok"}

@router.post("/video")
def generate_video(request: dict):
    try:
        result = video_service.generate_video(request)
        return {"message": "Video generated successfully", "data": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/auth")
def authenticate_user(request: dict):
    try:
        result = auth_service.authenticate(request)
        return {"message": "Authentication successful", "data": result}
    except Exception as e:
        raise HTTPException(status_code=401, detail=str(e))

@router.post("/storage")
def store_file(request: dict):
    try:
        result = storage_service.store(request)
        return {"message": "File stored successfully", "data": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
