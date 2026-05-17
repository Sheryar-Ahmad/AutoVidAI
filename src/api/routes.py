from fastapi import APIRouter

router = APIRouter()

@router.get("/video")
def get_video():
    return {"message": "Video service placeholder"}

@router.get("/auth")
def get_auth():
    return {"message": "Auth service placeholder"}

@router.get("/storage")
def get_storage():
    return {"message": "Storage service placeholder"}
