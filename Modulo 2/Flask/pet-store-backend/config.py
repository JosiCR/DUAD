import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIRECTORY = Path(__file__).resolve().parent

# Reads the values from the .env file (never committed to the repo).
load_dotenv(BASE_DIRECTORY / ".env")


class Config:
    DATABASE_URL = os.getenv(
        "DATABASE_URL",
        "postgresql+psycopg://postgres:PLACEHOLDER@localhost:5432/pet_store",
    )

    REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
    REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))
    REDIS_PASSWORD = os.getenv("REDIS_PASSWORD") or None

    KEYS_DIRECTORY = BASE_DIRECTORY / "keys"
    JWT_PRIVATE_KEY = None  # Loaded from keys/private.pem when None
    JWT_PUBLIC_KEY = None  # Loaded from keys/public.pem when None
    ACCESS_TOKEN_EXPIRATION = 60 * 15  # 15 minutes
    REFRESH_TOKEN_EXPIRATION = 60 * 60 * 24 * 7  # 7 days

    TESTING = False
