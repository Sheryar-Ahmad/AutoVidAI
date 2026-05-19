from fastapi import APIRouter
from src.services import video_service, auth_service, storage_service
from . import routes_storage
from . import routes_download   # <-- add this line

router = APIRouter()

# Existing routes
@router.get("/health")
def health_check():
    return {"status": "ok"}

# Include storage routes
router.include_router(routes_storage.router)

# Include download routes
router.include_router(routes_download.router)
