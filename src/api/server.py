from fastapi import FastAPI
from src.api import routes

app = FastAPI(title="AutoVidAI", version="1.0.0")

# Include routes
app.include_router(routes.router)

# Health check endpoint
@app.get("/health")
def health_check():
    return {"status": "ok", "message": "AutoVidAI backend is running"}
