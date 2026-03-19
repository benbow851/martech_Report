# ============================================================
# sheets_helper.py — Google Sheets Lead Storage
# ============================================================
# Requires:
#   pip install gspread>=6.0.0 google-auth>=2.0.0
#
# Setup:
#   1. Create a Google Service Account (see GOOGLE_SHEETS_SETUP.md)
#   2. Download credentials JSON and point GOOGLE_CREDENTIALS_JSON to it
#   3. Share your target Google Sheet with the service account email
#   4. Set GOOGLE_SHEETS_ID to the spreadsheet ID from its URL
# ============================================================

import os
import json
import logging
from datetime import datetime

logger = logging.getLogger(__name__)

# ── Lazy imports: only fail at call-time if not installed ──
try:
    import gspread
    from google.oauth2.service_account import Credentials
    _GSPREAD_AVAILABLE = True
except ImportError:
    _GSPREAD_AVAILABLE = False
    logger.warning("[Sheets] gspread / google-auth not installed. "
                   "Run: pip install gspread google-auth")

# Column order in the Google Sheet
COLUMNS = [
    "Timestamp",
    "Lead ID",
    "Customer Name",
    "Email",
    "Phone",
    "Brand",
    "Competitors",
    "Market",
    "Company",
    "Consent",
    "Status",
    "Report URL Full",
    "Report URL Locked",
]

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive.file",
]

SHEET_NAME = "Leads"


def _get_client():
    """Return an authenticated gspread client, or raise if not configured."""
    if not _GSPREAD_AVAILABLE:
        raise RuntimeError(
            "gspread is not installed. Run: pip install gspread google-auth"
        )

    creds_path = os.environ.get("GOOGLE_CREDENTIALS_JSON", "")
    if not creds_path:
        raise RuntimeError(
            "GOOGLE_CREDENTIALS_JSON env var not set. "
            "Point it to your service-account JSON file."
        )

    # Resolve relative paths from this module's directory so the app works
    # regardless of what the current working directory is when it's started.
    if not os.path.isabs(creds_path):
        module_dir = os.path.dirname(os.path.abspath(__file__))
        candidate = os.path.join(module_dir, creds_path)
        if os.path.isfile(candidate):
            creds_path = candidate

    if os.path.isfile(creds_path):
        creds = Credentials.from_service_account_file(creds_path, scopes=SCOPES)
    else:
        # Allow the env var to contain raw JSON (useful for Render secrets)
        try:
            info = json.loads(creds_path)
            creds = Credentials.from_service_account_info(info, scopes=SCOPES)
        except json.JSONDecodeError:
            raise RuntimeError(
                f"GOOGLE_CREDENTIALS_JSON is not a valid file path or JSON string: {creds_path!r}"
            )

    return gspread.authorize(creds)


def _get_worksheet():
    """Open (or create) the Leads worksheet."""
    sheets_id = os.environ.get("GOOGLE_SHEETS_ID", "")
    if not sheets_id:
        raise RuntimeError(
            "GOOGLE_SHEETS_ID env var not set. "
            "Set it to the spreadsheet ID from its URL."
        )

    client = _get_client()
    spreadsheet = client.open_by_key(sheets_id)

    # Find or create the "Leads" worksheet
    try:
        ws = spreadsheet.worksheet(SHEET_NAME)
    except gspread.WorksheetNotFound:
        ws = spreadsheet.add_worksheet(title=SHEET_NAME, rows=1000, cols=len(COLUMNS))
        # Write header row
        ws.append_row(COLUMNS, value_input_option="USER_ENTERED")
        logger.info("[Sheets] Created '%s' worksheet with headers.", SHEET_NAME)

    # Ensure header exists (first row)
    existing_header = ws.row_values(1)
    if not existing_header or existing_header[0] != "Timestamp":
        ws.insert_row(COLUMNS, index=1)
        logger.info("[Sheets] Inserted header row into existing worksheet.")

    return ws


def append_lead(lead_id, customer_name, email, phone, brand, competitors,
                market, company, consent, base_url=""):
    """Append a new lead row to the Google Sheet.

    Parameters
    ----------
    lead_id       : str  — UUID for the lead
    customer_name : str
    email         : str
    phone         : str  — may be empty
    brand         : str
    competitors   : str  — comma-separated
    market        : str
    company       : str  — may be empty
    consent       : bool — True if user consented to be contacted
    base_url      : str  — used to build the report URLs
    """
    if not _GSPREAD_AVAILABLE:
        logger.warning("[Sheets] gspread not available — skipping append_lead.")
        return

    try:
        ws = _get_worksheet()
        row = [
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),   # Timestamp
            lead_id,                                          # Lead ID
            customer_name,                                    # Customer Name
            email,                                            # Email
            phone,                                            # Phone
            brand,                                            # Brand
            competitors,                                      # Competitors
            market,                                           # Market
            company,                                          # Company
            "Yes" if consent else "No",                       # Consent
            "pending",                                        # Status
            "",                                               # Report URL Full (filled on complete)
            "",                                               # Report URL Locked (filled on complete)
        ]
        ws.append_row(row, value_input_option="USER_ENTERED")
        logger.info("[Sheets] Appended lead %s to sheet.", lead_id)
    except Exception as exc:
        # Never crash the main app — just log
        logger.error("[Sheets] append_lead failed for %s: %s", lead_id, exc)


def update_lead_status(lead_id, status,
                       report_url_locked="", report_url_full=""):
    """Find the lead row by Lead ID and update Status (+ URLs when complete).

    Parameters
    ----------
    lead_id           : str
    status            : str  — 'processing', 'complete', 'failed'
    report_url_locked : str  — URL of locked version (sent to user via email)
    report_url_full   : str  — URL of full/unlocked version (for walk-by visitors)
    """
    if not _GSPREAD_AVAILABLE:
        return

    try:
        ws = _get_worksheet()

        header = ws.row_values(1)
        try:
            id_col   = header.index("Lead ID")          + 1
            stat_col = header.index("Status")           + 1
            url_full_col   = header.index("Report URL Full")   + 1
            url_locked_col = header.index("Report URL Locked") + 1
        except ValueError as ve:
            logger.error("[Sheets] Missing column in header: %s", ve)
            return

        cell = ws.find(lead_id, in_column=id_col)
        if cell is None:
            logger.warning("[Sheets] Lead ID %s not found in sheet.", lead_id)
            return

        ws.update_cell(cell.row, stat_col, status)

        if report_url_locked:
            ws.update_cell(cell.row, url_locked_col, report_url_locked)
        if report_url_full:
            ws.update_cell(cell.row, url_full_col,   report_url_full)

        logger.info("[Sheets] Updated lead %s → status=%s", lead_id, status)
    except Exception as exc:
        logger.error("[Sheets] update_lead_status failed for %s: %s", lead_id, exc)
