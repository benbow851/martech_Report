# ============================================================
# config.example.py — Template สำหรับตั้งค่า config.py
# ============================================================
# วิธีใช้:
#   1. Copy ไฟล์นี้ → config.py
#   2. ใส่ค่าจริงแทน placeholder ด้านล่าง
#   3. config.py จะถูก .gitignore ไว้ ไม่ถูก push ขึ้น GitHub
# ============================================================

# Ahrefs API Key (สร้างได้ที่ ahrefs.com/api)
AHREFS_API_KEY = "YOUR_AHREFS_API_KEY_HERE"

# Flask Secret Key (ใส่ random string อะไรก็ได้ ยาวๆ)
SECRET_KEY = "your-random-secret-key-change-this"

# Base URL ของ Application (เปลี่ยนถ้า Deploy บน Cloud)
BASE_URL = "http://localhost:5001"

# ============================================================
# Gmail SMTP — ตั้งค่าอีเมลสำหรับส่ง Report
# ============================================================
# วิธีสร้าง App Password:
#   1. ไปที่ myaccount.google.com > Security
#   2. เปิด 2-Step Verification ก่อน
#   3. ค้นหา "App passwords" > สร้าง App password สำหรับ Mail
#   4. คัดลอก Password 16 หลักมาใส่ด้านล่าง

GMAIL_USER = "your-email@gmail.com"          # อีเมลที่ใช้ส่ง
GMAIL_APP_PASSWORD = "xxxx xxxx xxxx xxxx"   # App Password 16 หลัก

# ============================================================
# Report Settings
# ============================================================
REPORT_COUNTRY = "th"      # ประเทศ (th = Thailand)
REPORT_PROMPTS = "ahrefs"  # ประเภท Prompts ของ Ahrefs

# AI Data Sources ที่จะดึงข้อมูล
DATA_SOURCES = [
    "google_ai_overviews",
    "chatgpt",
    "gemini",
]

# Label แสดงผลของแต่ละ Data Source
DATA_SOURCE_LABELS = {
    "google_ai_overviews": "AI Overviews",
    "chatgpt":             "ChatGPT",
    "gemini":              "Gemini",
}

# ============================================================
# Google Sheets — Lead Storage (ดู GOOGLE_SHEETS_SETUP.md)
# ============================================================
# GOOGLE_SHEETS_ID  = ID ของ Spreadsheet จาก URL
#   ตัวอย่าง URL: https://docs.google.com/spreadsheets/d/1BxiMVs0XRA5nFMdKvBdBZjgmUUqptlbs74OgVE2upms/edit
#   ID คือ:        1BxiMVs0XRA5nFMdKvBdBZjgmUUqptlbs74OgVE2upms
#
# GOOGLE_CREDENTIALS_JSON = path ไปยัง Service Account JSON file
#   หรือ ใส่ JSON string โดยตรง (ใช้สำหรับ Render/Vercel Secrets)

GOOGLE_SHEETS_ID          = "YOUR_GOOGLE_SHEETS_ID_HERE"
GOOGLE_CREDENTIALS_JSON   = "path/to/service-account-credentials.json"
