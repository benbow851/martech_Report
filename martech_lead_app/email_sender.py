# ============================================================
# email_sender.py — ส่ง Email ผ่าน Gmail SMTP
# ============================================================

import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from config import GMAIL_USER, GMAIL_APP_PASSWORD


def send_report_email(to_email, brand, company, report_url):
    """
    ส่ง Email แจ้ง Report พร้อม URL ให้ลูกค้า
    """
    subject = f"🎯 AI Visibility Report ของคุณพร้อมแล้ว — {brand}"

    company_name = company if company else brand

    html_body = f"""
<!DOCTYPE html>
<html>
<head>
<meta charset="UTF-8">
<style>
  body {{ font-family: 'Segoe UI', Arial, sans-serif; background:#f5f7fa;
    margin:0; padding:0; color:#1a202c; }}
  .container {{ max-width:600px; margin:40px auto; background:#fff;
    border-radius:16px; overflow:hidden;
    box-shadow:0 4px 20px rgba(0,0,0,0.08); }}
  .header {{ background:linear-gradient(135deg,#0f172a 0%,#1e3a5f 100%);
    padding:36px 40px; color:#fff; text-align:center; }}
  .header h1 {{ font-size:22px; font-weight:800; margin:0 0 6px; }}
  .header p {{ font-size:13px; opacity:.7; margin:0; }}
  .body {{ padding:36px 40px; }}
  .body h2 {{ font-size:18px; font-weight:700; margin-bottom:12px; }}
  .body p {{ font-size:14px; line-height:1.7; color:#4a5568; margin-bottom:14px; }}
  .btn {{
    display:inline-block; background:#E63946; color:#fff;
    padding:14px 32px; border-radius:10px; font-weight:700;
    font-size:15px; text-decoration:none; margin:16px 0;
    letter-spacing:.3px;
  }}
  .features {{ background:#f8fafc; border-radius:10px; padding:20px 24px;
    margin:20px 0; }}
  .feature {{ display:flex; align-items:flex-start; gap:12px;
    margin-bottom:12px; font-size:13px; color:#4a5568; }}
  .feature:last-child {{ margin-bottom:0; }}
  .feature-icon {{ font-size:18px; flex-shrink:0; }}
  .footer {{ background:#f8fafc; padding:20px 40px; text-align:center;
    font-size:11px; color:#a0aec0; border-top:1px solid #e2e8f0; }}
  .url-box {{ background:#f0f4f8; border-radius:8px; padding:12px 16px;
    font-size:12px; color:#4a5568; word-break:break-all;
    border:1px solid #e2e8f0; margin-top:10px; }}
</style>
</head>
<body>
<div class="container">
  <div class="header">
    <h1>🎯 AI Visibility Report พร้อมแล้ว!</h1>
    <p>สำหรับ {company_name} | Powered by Ahrefs Brand Radar</p>
  </div>
  <div class="body">
    <h2>สวัสดีครับ,</h2>
    <p>
      Report <b>AI Visibility</b> ของ <b>{brand}</b> ที่คุณขอไว้จากบูธ NerdOptimize
      ในงาน Martech Thailand พร้อมให้ดูแล้วครับ!
    </p>
    <p>
      Report นี้แสดงข้อมูล AI Share of Voice และ Brand Visibility
      เปรียบเทียบกับคู่แข่ง บน AI Platforms ต่างๆ เช่น
      Google AI Overviews, ChatGPT, Gemini, Perplexity และ Copilot
    </p>

    <div class="features">
      <div class="feature">
        <span class="feature-icon">📊</span>
        <span><b>AI Share of Voice</b> — % การถูกกล่าวถึงเทียบคู่แข่ง</span>
      </div>
      <div class="feature">
        <span class="feature-icon">🤖</span>
        <span><b>Platform Comparison</b> — AI Overviews, ChatGPT และ Gemini</span>
      </div>
      <div class="feature">
        <span class="feature-icon">📈</span>
        <span><b>Trend Analysis</b> — ข้อมูลย้อนหลัง 30 วัน</span>
      </div>
      <div class="feature">
        <span class="feature-icon">🔗</span>
        <span><b>Top Cited Domains</b> — Domain ที่ AI อ้างอิงบ่อยที่สุด</span>
      </div>
    </div>

    <div style="text-align:center; margin:28px 0;">
      <a href="{report_url}" class="btn">👁 ดู AI Visibility Report</a>
    </div>

    <p style="font-size:12px;color:#718096;">
      หากปุ่มด้านบนไม่ทำงาน คัดลอก URL นี้ไปวางในเบราว์เซอร์:
    </p>
    <div class="url-box">{report_url}</div>
  </div>
  <div class="footer">
    NerdOptimize &nbsp;|&nbsp; <a href="https://nerdoptimize.com">nerdoptimize.com</a>
    &nbsp;|&nbsp; hello@nerdoptimize.com<br>
    Bangkok, Thailand &nbsp;|&nbsp; Powered by Ahrefs Brand Radar API
  </div>
</div>
</body>
</html>
"""

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"]    = f"NerdOptimize AI Report <{GMAIL_USER}>"
    msg["To"]      = to_email

    # Plain text fallback
    text_body = f"""
สวัสดีครับ,

AI Visibility Report ของ {brand} พร้อมแล้ว!

ดู Report ได้ที่: {report_url}

Report นี้แสดงข้อมูล AI Share of Voice และ Brand Visibility
เปรียบเทียบกับคู่แข่ง บน AI Platforms ต่างๆ

NerdOptimize | nerdoptimize.com
"""
    msg.attach(MIMEText(text_body, "plain", "utf-8"))
    msg.attach(MIMEText(html_body, "html",  "utf-8"))

    try:
        print(f"[Email] Connecting to smtp.gmail.com:465 as {GMAIL_USER}...")
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.set_debuglevel(0)
            server.login(GMAIL_USER, GMAIL_APP_PASSWORD)
            server.sendmail(GMAIL_USER, to_email, msg.as_string())
        print(f"[Email] ✅ Sent successfully to {to_email}")
        return True
    except smtplib.SMTPAuthenticationError as e:
        print(f"[Email] ❌ Auth failed — ตรวจสอบ GMAIL_USER และ App Password ใน config.py: {e}")
        return False
    except smtplib.SMTPRecipientsRefused as e:
        print(f"[Email] ❌ Recipient refused: {to_email} — {e}")
        return False
    except Exception as e:
        print(f"[Email] ❌ Failed: {type(e).__name__}: {e}")
        return False
