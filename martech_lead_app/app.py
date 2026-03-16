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

from config import BASE_URL, SECRET_KEY, AHREFS_API_KEY
from ahrefs_api import get_brand_radar_data
from report_generator import generate_report_html
from email_sender import send_report_email
from sheets_helper import append_lead, update_lead_status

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
                id              TEXT PRIMARY KEY,
                brand           TEXT NOT NULL,
                competitors     TEXT NOT NULL,
                market          TEXT NOT NULL,
                email           TEXT NOT NULL,
                company         TEXT,
                customer_name   TEXT,
                phone           TEXT,
                consent         INTEGER DEFAULT 0,
                created_at      TEXT NOT NULL,
                status          TEXT DEFAULT 'pending',
                report_html     TEXT,
                report_html_full TEXT
            )
        """)
        # Migrate existing tables that lack new columns (idempotent)
        existing = {row[1] for row in conn.execute("PRAGMA table_info(leads)")}
        for col, typedef in [
            ("customer_name",   "TEXT"),
            ("phone",           "TEXT"),
            ("consent",         "INTEGER DEFAULT 0"),
            ("report_html_full","TEXT"),
        ]:
            if col not in existing:
                conn.execute(f"ALTER TABLE leads ADD COLUMN {col} {typedef}")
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
    update_lead_status(lead_id, "processing")

    try:
        # 1. Fetch Ahrefs Brand Radar data
        data = get_brand_radar_data(brand, competitors, market)

        # 2. Generate both report versions
        report_html      = generate_report_html(
            brand, competitors, market, company, data, lead_id, locked=True
        )
        report_html_full = generate_report_html(
            brand, competitors, market, company, data, lead_id, locked=False
        )

        # 3. Save both to DB
        with get_db() as conn:
            conn.execute(
                "UPDATE leads SET status='complete', report_html=?, report_html_full=? WHERE id=?",
                (report_html, report_html_full, lead_id)
            )

        # 4. Update Sheets with both URLs
        report_url_locked = f"{BASE_URL}/report/{lead_id}"
        report_url_full   = f"{BASE_URL}/report/{lead_id}/full"
        update_lead_status(lead_id, "complete",
                           report_url_locked=report_url_locked,
                           report_url_full=report_url_full)
        print(f"[Report] Complete for lead {lead_id}")

        # 5. Send email (locked version — user receives this)
        send_report_email(email, brand, company, report_url_locked)

    except Exception as e:
        print(f"[Report] ERROR for lead {lead_id}: {e}")
        import traceback; traceback.print_exc()
        with get_db() as conn:
            conn.execute(
                "UPDATE leads SET status='failed' WHERE id=?", (lead_id,)
            )
        update_lead_status(lead_id, "failed")


# ──────────────────────────────────────────────────────────
# Routes
# ──────────────────────────────────────────────────────────
@app.route("/")
def index():
    return render_template("form.html")


@app.route("/submit", methods=["POST"])
def submit():
    brand         = request.form.get("brand", "").strip()
    competitor_1  = request.form.get("competitor_1", "").strip()
    competitor_2  = request.form.get("competitor_2", "").strip()
    competitor_3  = request.form.get("competitor_3", "").strip()
    market        = request.form.get("market", "").strip()
    email         = request.form.get("email", "").strip()
    company       = request.form.get("company", "").strip()
    customer_name = request.form.get("customer_name", "").strip()
    phone         = request.form.get("phone", "").strip()
    consent       = bool(request.form.get("consent"))   # checkbox → True/False

    # Merge competitors — กรอง empty แล้ว join ด้วย comma
    competitors = ",".join(
        c for c in [competitor_1, competitor_2, competitor_3] if c
    )

    # Validation
    errors = []
    if not customer_name: errors.append("กรุณากรอกชื่อ-นามสกุล")
    if not brand:         errors.append("กรุณากรอกชื่อแบรนด์")
    if not competitors:   errors.append("กรุณากรอกคู่แข่งอย่างน้อย 1 แบรนด์")
    if not market:        errors.append("กรุณากรอก Market / Niche")
    if not email:         errors.append("กรุณากรอกอีเมล")
    elif "@" not in email: errors.append("รูปแบบอีเมลไม่ถูกต้อง")
    if not consent:       errors.append("กรุณายินยอมให้ติดต่อกลับ เพื่อรับ Report")

    if errors:
        return render_template("form.html", errors=errors,
                               brand=brand,
                               competitor_1=competitor_1,
                               competitor_2=competitor_2,
                               competitor_3=competitor_3,
                               market=market, email=email, company=company,
                               customer_name=customer_name, phone=phone)

    # Create lead
    lead_id    = str(uuid.uuid4())
    created_at = datetime.now().isoformat()

    with get_db() as conn:
        conn.execute(
            """INSERT INTO leads
               (id, brand, competitors, market, email, company,
                customer_name, phone, consent, created_at, status, report_html)
               VALUES (?,?,?,?,?,?,?,?,?,?,'pending',NULL)""",
            (lead_id, brand, competitors, market, email, company,
             customer_name, phone, 1 if consent else 0, created_at)
        )

    # Write CRM data to Google Sheets (non-blocking — errors are caught inside)
    append_lead(
        lead_id=lead_id,
        customer_name=customer_name,
        email=email,
        phone=phone,
        brand=brand,
        competitors=competitors,
        market=market,
        company=company,
        consent=consent,
        base_url=BASE_URL,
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


@app.route("/report/<lead_id>/full")
def view_report_full(lead_id):
    """Full (unlocked) version — for walk-by visitors who request the link."""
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
        html = row["report_html_full"] or row["report_html"]
        return Response(html, content_type="text/html; charset=utf-8")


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
    port = int(os.environ.get("PORT", 5001))
    print("=" * 50)
    print("  NerdOptimize — AI Visibility Lead App")
    print(f"  Running at: {BASE_URL}")
    print("=" * 50)
    if not AHREFS_API_KEY and not os.environ.get("VERCEL"):
        print("  ⚠️  AHREFS_API_KEY ไม่ได้ตั้งค่า — ตรวจสอบ .env")
    print("")
    app.run(debug=True, host="0.0.0.0", port=port)
