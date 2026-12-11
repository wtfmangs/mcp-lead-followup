import base64
import logging
import os
import sys
from datetime import date, datetime
from email.message import EmailMessage
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from mcp.server.fastmcp import FastMCP

logging.basicConfig(
    stream=sys.stderr, level=logging.INFO, format="%(asctime)s %(message)s"
)
log = logging.getLogger("lead-followup")

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets.readonly",
    "https://www.googleapis.com/auth/gmail.compose",
]

SPREADSHEET_ID = os.environ["LEADS_SPREADSHEET_ID"]
SHEET_RANGE = os.environ.get("LEADS_SHEET_RANGE", "Leads!A1:F")
CREDENTIALS_PATH = Path(os.environ.get("GOOGLE_CREDENTIALS_PATH", "credentials.json"))
TOKEN_PATH = Path(os.environ.get("GOOGLE_TOKEN_PATH", "token.json"))

mcp = FastMCP("lead-followup")


def get_credentials() -> Credentials:
    creds = (
        Credentials.from_authorized_user_file(str(TOKEN_PATH), SCOPES)
        if TOKEN_PATH.exists()
        else None
    )
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(
                str(CREDENTIALS_PATH), SCOPES
            )
            creds = flow.run_local_server(port=0)
        TOKEN_PATH.write_text(creds.to_json())
    return creds


def fetch_sheet_rows() -> list[dict[str, str]]:
    service = build("sheets", "v4", credentials=get_credentials())
    result = service.spreadsheets().values().get(
        spreadsheetId=SPREADSHEET_ID,
        range=SHEET_RANGE,
    ).execute()
    rows = result.get("values", [])
    if len(rows) < 2:
        return []

    headers = [h.strip().lower().replace(" ", "_") for h in rows[0]]
    leads = []
    for row in rows[1:]:
        padded = row + [""] * (len(headers) - len(row))
        leads.append(dict(zip(headers, padded)))
    return leads


@mcp.tool()
def list_stale_leads(days: int = 7) -> list[dict]:
    """Return active leads with no contact in at least `days` days.

    Use this first to find who needs a follow-up. Returns only compact summary
    fields (name, company, status, days_since_contact) without full notes.
    """
    log.info("tool=list_stale_leads days=%d", days)
    try:
        leads = fetch_sheet_rows()
    except HttpError as err:
        return [{"error": f"Google Sheets API error: {err.reason}"}]

    today = date.today()
    stale = []
    for lead in leads:
        if lead.get("status", "").strip().lower() in {"closed", "won", "lost"}:
            continue
        raw_date = lead.get("last_contact_date", "").strip()
        try:
            last_contact = datetime.strptime(raw_date, "%Y-%m-%d").date()
        except ValueError:
            continue
        gap = (today - last_contact).days
        if gap >= days:
            stale.append({
                "name": lead.get("name", ""),
                "company": lead.get("company", ""),
                "status": lead.get("status", ""),
                "days_since_contact": gap,
            })
    return stale


@mcp.tool()
def get_lead(name: str) -> dict:
    """Fetch full details, email address, and notes for one lead by name.

    Call this before drafting an email so the message reflects the lead's notes.
    """
    log.info("tool=get_lead name=%s", name)
    try:
        leads = fetch_sheet_rows()
    except HttpError as err:
        return {"error": f"Google Sheets API error: {err.reason}"}

    target = name.strip().lower()
    for lead in leads:
        if lead.get("name", "").strip().lower() == target:
            if not lead.get("email", "").strip():
                return {
                    "error": f"Lead '{lead.get('name')}' has no email address on file."
                }
            return lead
    return {"error": f"No lead found matching '{name}'."}


@mcp.tool()
def create_gmail_draft(to_email: str, subject: str, body: str) -> dict:
    """Save a plain-text follow-up email as a Gmail draft. Never sends the email."""
    log.info("tool=create_gmail_draft to=%s subject=%s", to_email, subject)
    if not to_email or "@" not in to_email:
        return {"error": "Valid recipient email address is required."}

    try:
        service = build("gmail", "v1", credentials=get_credentials())
        msg = EmailMessage()
        msg["To"] = to_email
        msg["Subject"] = subject
        msg.set_content(body)
        encoded = base64.urlsafe_b64encode(msg.as_bytes()).decode("utf-8")

        draft = service.users().drafts().create(
            userId="me",
            body={"message": {"raw": encoded}},
        ).execute()
        return {"status": "draft_created", "draft_id": draft["id"], "to": to_email}
    except HttpError as err:
        return {"error": f"Gmail API error: {err.reason}"}


if __name__ == "__main__":
    if "--auth" in sys.argv:
        get_credentials()
        print("OAuth token saved to", TOKEN_PATH)
    else:
        mcp.run()
