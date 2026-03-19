# Martech Brand Radar — AI Visibility Lead App

NerdOptimize AI Visibility Report form — collect leads, generate Ahrefs Brand Radar reports, and send via email.

## Quick Start (Local)

```bash
cd martech_lead_app
cp .env.example .env
# Edit .env — add AHREFS_API_KEY, GMAIL_*, etc.
pip install -r requirements.txt
python app.py
```

Open **http://localhost:5001**

## Project Structure

```
Martech_Brand_Radar/
├── api/
│   └── index.py          # Vercel serverless entry point
├── martech_lead_app/     # Main Flask application
│   ├── app.py            # Flask routes
│   ├── ahrefs_api.py     # Ahrefs Brand Radar API
│   ├── report_generator.py
│   ├── email_sender.py
│   ├── sheets_helper.py  # Google Sheets CRM (optional)
│   ├── config.py         # Reads from env vars
│   ├── config.example.py # Legacy config template
│   ├── .env.example      # Env var template
│   ├── templates/
│   ├── requirements.txt
│   ├── start.sh          # Run script
│   └── GOOGLE_SHEETS_SETUP.md
├── vercel.json           # Vercel deployment config
├── requirements.txt      # Root deps (for Vercel)
├── export_report.py      # Dev: export reports to HTML
└── DEPLOYMENT.md         # Deploy guide (Vercel, Render)
```

## Environment Variables

| Variable | Required | Description |
|----------|----------|-------------|
| `AHREFS_API_KEY` | Yes | Ahrefs API key for Brand Radar |
| `SECRET_KEY` | Yes | Flask session secret |
| `BASE_URL` | Yes (deploy) | App URL, e.g. `https://your-app.vercel.app` |
| `GMAIL_USER` | Yes | Gmail address for sending reports |
| `GMAIL_APP_PASSWORD` | Yes | Gmail App Password (16 chars) |
| `GOOGLE_SHEETS_ID` | No | Spreadsheet ID for CRM |
| `GOOGLE_CREDENTIALS_JSON` | No | Service account JSON path or string |

## Deployment

See **[DEPLOYMENT.md](DEPLOYMENT.md)** for Vercel and Render setup.

## Admin

- **Admin dashboard**: `/admin` — view leads, regenerate reports
- **Export reports**: `python export_report.py` — list/export from DB

## License

Private — NerdOptimize
