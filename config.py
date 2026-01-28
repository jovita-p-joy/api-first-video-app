import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    MONGO_URI = os.getenv("MONGO_URI")
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY")
    JWT_ACCESS_TOKEN_EXPIRES = 3600  # 1 hour

    if not MONGO_URI:
        raise ValueError("❌ MONGO_URI not set in .env")

    if not JWT_SECRET_KEY:
        raise ValueError("❌ JWT_SECRET_KEY not set in .env")
