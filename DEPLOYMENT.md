# Deployment Guide — Martech Brand Radar

Deploy options: **Vercel** (serverless) or **Render** (web service).

---

## Option 1: Vercel (Serverless)

### 1. Connect GitHub

1. Go to [vercel.com](https://vercel.com) → **Add New** → **Project**
2. Import `benbow851/martech_Report` (or your fork)
3. Vercel auto-detects the project

### 2. Build & Output

- **Framework Preset**: Other
- **Root Directory**: `.` (project root)
- **Build Command**: (leave default or `pip install -r requirements.txt`)
- **Output Directory**: (leave default)

### 3. Environment Variables

In **Settings → Environment Variables**, add:

| Name | Value |
|------|-------|
| `AHREFS_API_KEY` | Your Ahrefs API key |
| `SECRET_KEY` | Random string for sessions |
| `BASE_URL` | `https://your-app.vercel.app` (after first deploy) |
| `GMAIL_USER` | Gmail address |
| `GMAIL_APP_PASSWORD` | Gmail App Password |
| `REPORT_COUNTRY` | `th` |
| `REPORT_PROMPTS` | `ahrefs` |
| `GOOGLE_SHEETS_ID` | (optional) Spreadsheet ID |
| `GOOGLE_CREDENTIALS_JSON` | (optional) Service account JSON string |

### 4. Deploy

Click **Deploy**. The `vercel.json` routes all traffic to `api/index.py`.

**Note**: Vercel serverless has execution time limits. Report generation can take 1–2 minutes; if it times out, consider Render.

---

## Option 2: Render (Web Service)

### 1. Connect GitHub

1. Go to [render.com](https://render.com) → **New** → **Web Service**
2. Connect your GitHub repo: `benbow851/martech_Report`

### 2. Configure Service

| Setting | Value |
|---------|-------|
| **Name** | `martech-brand-radar` (or any) |
| **Region** | Singapore (or nearest) |
| **Branch** | `main` |
| **Root Directory** | `martech_lead_app` |
| **Runtime** | Python 3 |
| **Build Command** | `pip install -r requirements.txt` |
| **Start Command** | `gunicorn app:app` |

### 3. Add gunicorn

Ensure `martech_lead_app/requirements.txt` includes:

```
gunicorn>=21.0.0
```

### 4. Environment Variables

In **Environment** tab, add the same variables as Vercel (see table above).

Set `BASE_URL` to your Render URL, e.g. `https://martech-brand-radar.onrender.com`.

### 5. Deploy

Click **Create Web Service**. Render builds and deploys automatically.

**Note**: Free tier instances spin down after 15 min inactivity; first request may take ~30s to wake.

---

## Post-Deploy Checklist

- [ ] Set `BASE_URL` to the live URL (for report links in emails)
- [ ] Test form submission and report generation
- [ ] Verify email delivery
- [ ] (Optional) Configure Google Sheets for CRM

---

## Troubleshooting

| Issue | Fix |
|-------|-----|
| 403 from Ahrefs API | Check `AHREFS_API_KEY`; ensure Brand Radar access |
| Email not sending | Verify `GMAIL_APP_PASSWORD` (App Password, not account password) |
| Report timeout | Use Render instead of Vercel for long-running jobs |
| Google Sheets error | See `martech_lead_app/GOOGLE_SHEETS_SETUP.md` |
