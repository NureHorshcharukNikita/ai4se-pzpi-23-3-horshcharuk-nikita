"""Load the local .env so integration tests get GEMINI_API_KEY like the server does."""

from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[2] / ".env")
