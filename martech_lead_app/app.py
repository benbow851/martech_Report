# ============================================================
# app.py — Flask Application หลัก
# ============================================================

import sys
import os

# Ensure this directory is in sys.path so sibling modules
# (config, ahrefs_api, etc.) are importable regardless of
# the working directory Render/Vercel starts the process from.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import sqlite3
import threading
import uuid
from datetime import datetime

from flask import (
    Flask, render_template, request, redirect,
    url_for, jsonify, Response
)

from config import BASE_URL, SECRET_KEY
from ahrefs_api import get_brand_radar_data
from report_generator import generate_report_html
from email_sender import send_report_email

app = Flask(__name__)
app.secret_key = SECRET_KEY

# Vercel serverless filesystem is read-only except /tmp
# os.environ VERCEL=1 is set automatically by Vercel
if os.environ.get("VERCEL"):
    DATABASE = "/tmp/leads.db"
else:
    DATABASE = os.environ.get("LEADS_DB", os.path.join(os.path.dirname(os.path.abspath(__file__)), "leads.db"))


# ──────────────────────────────────────────────────────────
# Database helpers
# ──────────────────────────────────────────────────────────
def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS leads (
                id          TEXT PRIMARY KEY,
                brand       TEXT NOT NULL,
                competitors TEXT NOT NULL,
                market      TEXT NOT NULL,
                email       TEXT NOT NULL,
                company     TEXT,
                created_at  TEXT NOT NULL,
                status      TEXT DEFAULT 'pending',
                report_html TEXT
            )
        """)
    print("[DB] Initialized leads.db")


# ──────────────────────────────────────────────────────────
# Async Report Generation
# ──────────────────────────────────────────────────────────
def generate_report_async(lead_id, brand, competitors, market, email, company):
    """Run in background thread: fetch Ahrefs data → build HTML → email"""
    # Mark as processing
    with get_db() as conn:
        conn.execute(
            "UPDATE leads SET status='processing' WHERE id=?", (lead_id,)
        )

    try:
        # 1. Fetch Ahrefs Brand Radar data
        data = get_brand_radar_data(brand, competitors, market)

        # 2. Generate HTML report
        report_html = generate_report_html(
            brand, competitors, market, company, data, lead_id
        )

        # 3. Save to DB
        with get_db() as conn:
            conn.execute(
                "UPDATE leads SET status='complete', report_html=? WHERE id=?",
                (report_html, lead_id)
            )
        print(f"[Report] Complete for lead {lead_id}")

        # 4. Send email
        report_url = f"{BASE_URL}/report/{lead_id}"
        send_report_email(email, brand, company, report_url)

    except Exception as e:
        print(f"[Report] ERROR for lead {lead_id}: {e}")
        import traceback; traceback.print_exc()
        with get_db() as conn:
            conn.execute(
                "UPDATE leads SET status='failed' WHERE id=?", (lead_id,)
            )


# ──────────────────────────────────────────────────────────
# Routes
# ──────────────────────────────────────────────────────────
@app.route("/")
def index():
    return render_template("form.html")


@app.route("/submit", methods=["POST"])
def submit():
    brand        = request.form.get("brand", "").strip()
    competitor_1 = request.form.get("competitor_1", "").strip()
    competitor_2 = request.form.get("competitor_2", "").strip()
    competitor_3 = request.form.get("competitor_3", "").strip()
    market       = request.form.get("market", "").strip()
    email        = request.form.get("email", "").strip()
    company      = request.form.get("company", "").strip()

    # Merge competitors — กรอง empty แล้ว join ด้วย comma
    competitors = ",".join(
        c for c in [competitor_1, competitor_2, competitor_3] if c
    )

    # Validation
    errors = []
    if not brand:       errors.append("กรุณากรอกชื่อแบรนด์")
    if not competitors: errors.append("กรุณากรอกคู่แข่งอย่างน้อย 1 แบรนด์")
    if not market:      errors.append("กรุณากรอก Market / Niche")
    if not email:       errors.append("กรุณากรอกอีเมล")
    elif "@" not in email: errors.append("รูปแบบอีเมลไม่ถูกต้อง")

    if errors:
        return render_template("form.html", errors=errors,
                               brand=brand,
                               competitor_1=competitor_1,
                               competitor_2=competitor_2,
                               competitor_3=competitor_3,
                               market=market, email=email, company=company)

    # Create lead
    lead_id    = str(uuid.uuid4())
    created_at = datetime.now().isoformat()

    with get_db() as conn:
        conn.execute(
            "INSERT INTO leads VALUES (?,?,?,?,?,?,?,'pending',NULL)",
            (lead_id, brand, competitors, market, email, company, created_at)
        )

    # Launch background report generation
    t = threading.Thread(
        target=generate_report_async,
        args=(lead_id, brand, competitors, market, email, company),
        daemon=True
    )
    t.start()

    return render_template("success.html",
                           lead_id=lead_id, email=email,
                           brand=brand, base_url=BASE_URL)


@app.route("/report/<lead_id>")
def view_report(lead_id):
    with get_db() as conn:
        row = conn.execute(
            "SELECT * FROM leads WHERE id=?", (lead_id,)
        ).fetchone()

    if not row:
        return render_template("error.html", msg="ไม่พบ Report นี้"), 404

    status = row["status"]

    if status in ("pending", "processing"):
        return render_template("loading.html", lead_id=lead_id)
    elif status == "failed":
        return render_template("error.html",
                               msg="เกิดข้อผิดพลาดในการสร้าง Report กรุณาติดต่อทีมงาน")
    else:
        # Return the stored HTML report directly
        return Response(row["report_html"], content_type="text/html; charset=utf-8")


@app.route("/status/<lead_id>")
def check_status(lead_id):
    """JSON endpoint สำหรับ polling จาก loading page"""
    with get_db() as conn:
        row = conn.execute(
            "SELECT status FROM leads WHERE id=?", (lead_id,)
        ).fetchone()

    if not row:
        return jsonify({"status": "not_found"})
    return jsonify({"status": row["status"]})


@app.route("/admin")
def admin():
    """หน้า Admin ดู leads ทั้งหมด"""
    with get_db() as conn:
        leads = conn.execute(
            "SELECT id, brand, market, email, company, created_at, status FROM leads ORDER BY created_at DESC"
        ).fetchall()
    return render_template("admin.html", leads=leads)


# ──────────────────────────────────────────────────────────
# Init DB on module load (runs on both direct run AND Vercel import)
# ──────────────────────────────────────────────────────────
init_db()

# ──────────────────────────────────────────────────────────
# Entry Point
# ──────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("=" * 50)
    print("  NerdOptimize — AI Visibility Lead App")
    print(f"  Running at: {BASE_URL}")
    print("=" * 50)
    port = int(os.environ.get("PORT", 5001))
    app.run(debug=True, host="0.0.0.0", port=port)
