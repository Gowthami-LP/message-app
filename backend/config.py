"""Application configuration loaded from environment variables and .env."""

import os
from pathlib import Path

from dotenv import load_dotenv

# Load .env from project root without overriding existing environment variables
# (so Docker Compose, CI, and pytest fixtures take precedence).
ENV_PATH = Path(__file__).resolve().parents[1] / ".env"
load_dotenv(dotenv_path=ENV_PATH, override=False)

MONGO_URI = os.getenv("MONGO_URI", "mongodb://127.0.0.1:27017")
MONGO_DB = os.getenv("MONGO_DB", "message_app")
REDIS_URL = os.getenv("REDIS_URL", "redis://127.0.0.1:6379/0")
RABBITMQ_URL = os.getenv("RABBITMQ_URL", "")

COOKIE_SECURE = os.getenv("COOKIE_SECURE", "false").lower() == "true"
SESSION_COOKIE_NAME = os.getenv("SESSION_COOKIE_NAME", "chat_session")
SESSION_LIFETIME_SECONDS = int(os.getenv("SESSION_LIFETIME_SECONDS", str(8 * 3600)))
APP_HEADER_VALUE = os.getenv("APP_HEADER_VALUE", "chat")
SESSION_SECRET = os.getenv("SESSION_SECRET", "")
