# ============================================================
# config.py — อ่านค่าจาก Environment Variables
# ใช้ .env สำหรับ local dev / ใช้ Dashboard env vars บน Render
# ============================================================
import os
from dotenv import load_dotenv

# Load .env ถ้ามี (local development)
load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))

# ── Ahrefs API ────────────────────────────────────────────
AHREFS_API_KEY = os.environ.get("AHREFS_API_KEY", "")

# ── Flask ─────────────────────────────────────────────────
SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-key")
# Local: ใช้ PORT ที่รันจริงเสมอ / Deploy: ใช้ BASE_URL จาก env
_port = int(os.environ.get("PORT", 5001))
if os.environ.get("VERCEL") or os.environ.get("RENDER"):
    BASE_URL = os.environ.get("BASE_URL", "http://localhost:5001")
else:
    BASE_URL = f"http://localhost:{_port}"

# ── Gmail SMTP ────────────────────────────────────────────
GMAIL_USER         = os.environ.get("GMAIL_USER", "")
GMAIL_APP_PASSWORD = os.environ.get("GMAIL_APP_PASSWORD", "")

# ── Report Settings ───────────────────────────────────────
REPORT_COUNTRY = os.environ.get("REPORT_COUNTRY", "th")
REPORT_PROMPTS = os.environ.get("REPORT_PROMPTS", "ahrefs")

DATA_SOURCES = ["google_ai_overviews", "chatgpt", "gemini"]

DATA_SOURCE_LABELS = {
    "google_ai_overviews": "AI Overviews",
    "chatgpt":             "ChatGPT",
    "gemini":              "Gemini",
}
