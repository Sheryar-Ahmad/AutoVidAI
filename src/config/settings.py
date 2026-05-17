from dotenv import load_dotenv
import os

# Load .env file
load_dotenv()

APP_ENV = os.getenv("APP_ENV", "development")
APP_SECRET_KEY = os.getenv("APP_SECRET_KEY")
DATABASE_URL = os.getenv("DATABASE_URL")
VIDEO_API_KEY = os.getenv("VIDEO_API_KEY")
STORAGE_API_KEY = os.getenv("STORAGE_API_KEY")
JWT_SECRET = os.getenv("JWT_SECRET")
