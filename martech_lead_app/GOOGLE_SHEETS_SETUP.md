# Google Sheets Lead Storage — Setup Guide

เอกสารนี้อธิบายวิธีตั้งค่า Google Sheets เพื่อเก็บข้อมูล Lead จาก AI Visibility Report Form

---

## ภาพรวม (Overview)

เมื่อผู้ใช้กรอกฟอร์มและส่งข้อมูล ระบบจะ:
1. บันทึก Lead ลง SQLite (เพื่อใช้ serve `/report/<id>`)
2. **เขียนข้อมูล CRM ลง Google Sheet โดยอัตโนมัติ** พร้อม column:
   - Timestamp, Lead ID, Customer Name, Email, Phone,
     Brand, Competitors, Market, Company, Consent, Status, Report URL

---

## ขั้นตอนที่ 1 — สร้าง Google Cloud Project

1. ไปที่ [console.cloud.google.com](https://console.cloud.google.com)
2. คลิก **Select a project** → **New Project**
3. ตั้งชื่อ เช่น `nerdoptimize-leads` → คลิก **Create**

---

## ขั้นตอนที่ 2 — เปิดใช้งาน Google Sheets API

1. ใน Google Cloud Console ไปที่ **APIs & Services → Library**
2. ค้นหา `Google Sheets API` → คลิก **Enable**
3. ค้นหา `Google Drive API` → คลิก **Enable** (ต้องการสำหรับ file access)

---

## ขั้นตอนที่ 3 — สร้าง Service Account

1. ไปที่ **APIs & Services → Credentials**
2. คลิก **+ Create Credentials** → **Service account**
3. กรอกข้อมูล:
   - **Service account name**: `leads-writer` (หรือชื่ออะไรก็ได้)
   - **Service account ID**: จะถูกสร้างให้อัตโนมัติ
4. คลิก **Create and Continue** → **Done** (ไม่ต้องตั้งค่า Role เพิ่ม)

---

## ขั้นตอนที่ 4 — ดาวน์โหลด Credentials JSON

1. ในหน้า **Credentials** คลิกที่ Service Account ที่เพิ่งสร้าง
2. ไปที่ Tab **Keys** → **Add Key** → **Create new key**
3. เลือก **JSON** → คลิก **Create**
4. ไฟล์ JSON จะถูกดาวน์โหลดอัตโนมัติ — **เก็บไฟล์นี้ไว้อย่างปลอดภัย ห้าม commit ขึ้น Git!**

ตัวอย่างชื่อไฟล์: `nerdoptimize-leads-a1b2c3d4.json`

---

## ขั้นตอนที่ 5 — สร้าง Google Spreadsheet

1. ไปที่ [sheets.google.com](https://sheets.google.com) → สร้าง **New Spreadsheet**
2. ตั้งชื่อ เช่น `NerdOptimize Leads`
3. คัดลอก **Spreadsheet ID** จาก URL:
   ```
   https://docs.google.com/spreadsheets/d/[SPREADSHEET_ID]/edit
   ```
   ตัวอย่าง ID: `1BxiMVs0XRA5nFMdKvBdBZjgmUUqptlbs74OgVE2upms`

---

## ขั้นตอนที่ 6 — แชร์ Spreadsheet กับ Service Account

1. ใน Google Sheet คลิก **Share**
2. ใส่ **email ของ Service Account** (อยู่ในไฟล์ JSON ที่ดาวน์โหลด ช่อง `client_email`)
   ตัวอย่าง: `leads-writer@nerdoptimize-leads.iam.gserviceaccount.com`
3. ตั้ง Permission เป็น **Editor** → คลิก **Send**

---

## ขั้นตอนที่ 7 — ตั้งค่า Environment Variables

### วิธีที่ 1: ใช้ไฟล์ `.env` (Local Development)

สร้างหรือแก้ไขไฟล์ `.env` ในโฟลเดอร์ `martech_lead_app/`:

```env
AHREFS_API_KEY=your_ahrefs_key_here
SECRET_KEY=your-random-secret-key
BASE_URL=http://localhost:5001
GMAIL_USER=your-email@gmail.com
GMAIL_APP_PASSWORD=xxxx xxxx xxxx xxxx

# Google Sheets
GOOGLE_SHEETS_ID=1BxiMVs0XRA5nFMdKvBdBZjgmUUqptlbs74OgVE2upms
GOOGLE_CREDENTIALS_JSON=/absolute/path/to/nerdoptimize-leads-a1b2c3d4.json
```

### วิธีที่ 2: Render.com (Production)

1. ไปที่ Dashboard → Service → **Environment**
2. เพิ่ม Environment Variables:
   - `GOOGLE_SHEETS_ID` = Spreadsheet ID
   - `GOOGLE_CREDENTIALS_JSON` = **วาง JSON ทั้งหมดเป็น string เดียว** (Render รองรับ multiline secrets)

   วิธีวาง JSON เป็น string: เปิดไฟล์ JSON → คัดลอกทั้งหมด → วางตรงๆ ใน field Value ของ Render

---

## ขั้นตอนที่ 8 — ตรวจสอบการทำงาน

1. Start server: `python app.py`
2. กรอกฟอร์มที่ `http://localhost:5001`
3. ตรวจสอบ Google Sheet — ควรมี row ใหม่ใน worksheet **"Leads"** ปรากฏขึ้น

หาก worksheet "Leads" ยังไม่มี ระบบจะสร้างให้อัตโนมัติพร้อม header row

---

## Troubleshooting

| ปัญหา | วิธีแก้ไข |
|-------|-----------|
| `gspread not installed` | `pip install gspread google-auth` |
| `GOOGLE_CREDENTIALS_JSON env var not set` | ตรวจสอบไฟล์ `.env` หรือ Environment Variables ใน Render |
| `GOOGLE_SHEETS_ID env var not set` | ตรวจสอบ Spreadsheet ID ว่าถูกต้อง |
| `403 Forbidden` จาก Sheets API | ตรวจสอบว่าได้ Share Sheet กับ Service Account email แล้ว |
| `WorksheetNotFound` | ระบบจะสร้าง worksheet อัตโนมัติ — ตรวจสอบว่า Service Account มีสิทธิ์ Editor |
| Lead ไม่ปรากฏใน Sheet แต่ Report สร้างได้ | ดู logs — `[Sheets]` prefix — errors ถูก catch เพื่อไม่ให้กระทบ main flow |

---

## โครงสร้าง Google Sheet (Columns)

| Column | คำอธิบาย |
|--------|-----------|
| Timestamp | วันเวลาที่กรอกฟอร์ม (YYYY-MM-DD HH:MM:SS) |
| Lead ID | UUID สำหรับอ้างอิง |
| Customer Name | ชื่อ-นามสกุลผู้กรอกฟอร์ม |
| Email | อีเมล |
| Phone | เบอร์โทรศัพท์ (อาจว่าง) |
| Brand | ชื่อแบรนด์ที่วิเคราะห์ |
| Competitors | คู่แข่ง (comma-separated) |
| Market | Market / Niche |
| Company | ชื่อบริษัท (อาจว่าง) |
| Consent | Yes / No (ยินยอมให้ติดต่อกลับ) |
| Status | pending → processing → complete / failed |
| Report URL | ลิงก์ดู Report |
