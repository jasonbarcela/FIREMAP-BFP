import os
import secrets
from datetime import timedelta

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Config:
    # Set BFP_SECRET_KEY in production so sessions survive restarts.
    SECRET_KEY = os.environ.get("BFP_SECRET_KEY") or secrets.token_hex(32)
    DATABASE = os.environ.get("BFP_DATABASE") or os.path.join(BASE_DIR, "instance", "bfp.db")
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("BFP_HTTPS") == "1"  # set BFP_HTTPS=1 behind HTTPS
    PERMANENT_SESSION_LIFETIME = timedelta(hours=8)
    MAX_CONTENT_LENGTH = 1024 * 1024
    # Demo mode shows password-reset links on screen because no email server is connected.
    DEMO_MODE = os.environ.get("BFP_DEMO_MODE", "1") == "1"
    TESTING = False
