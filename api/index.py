# ============================================================
# api/index.py — Vercel Serverless Entry Point
# ============================================================
# Vercel expects a Python WSGI app at api/index.py
# This file:
#   1. Patches the 'config' module from Vercel env vars
#      (since config.py is gitignored and won't be deployed)
#   2. Exposes the Flask 'app' object for Vercel

import sys
import os
import types

# ── Add martech_lead_app to Python path ──────────────────────
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'martech_lead_app'))

# ── Inject config from environment variables ─────────────────
# On Vercel, set these in: Settings → Environment Variables
config_mod = types.ModuleType("config")
config_mod.AHREFS_API_KEY      = os.environ.get("AHREFS_API_KEY", "")
config_mod.SECRET_KEY          = os.environ.get("SECRET_KEY", "change-me-in-vercel")
config_mod.BASE_URL            = os.environ.get("BASE_URL", "https://your-app.vercel.app")
config_mod.GMAIL_USER          = os.environ.get("GMAIL_USER", "")
config_mod.GMAIL_APP_PASSWORD  = os.environ.get("GMAIL_APP_PASSWORD", "")
config_mod.REPORT_COUNTRY      = os.environ.get("REPORT_COUNTRY", "th")
config_mod.REPORT_PROMPTS      = os.environ.get("REPORT_PROMPTS", "ahrefs")
config_mod.DATA_SOURCES        = ["google_ai_overviews", "chatgpt", "gemini"]
config_mod.DATA_SOURCE_LABELS  = {
    "google_ai_overviews": "AI Overviews",
    "chatgpt":             "ChatGPT",
    "gemini":              "Gemini",
}
sys.modules["config"] = config_mod

# ── Import Flask app (after config is patched) ───────────────
from app import app  # noqa: E402

# Vercel uses 'app' as the handler
