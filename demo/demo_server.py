"""Run server.py with leads read from sample_leads.csv instead of Google Sheets.

For trying the tools without a Google account. Gmail drafts still need Google,
so create_gmail_draft is not part of this demo.
"""
import csv
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("LEADS_SPREADSHEET_ID", "demo-csv")

import server  # noqa: E402

CSV_PATH = Path(os.environ.get("LEADS_CSV_PATH", ROOT / "sample_leads.csv"))


def fetch_rows_from_csv() -> list[dict[str, str]]:
    with CSV_PATH.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


server.fetch_sheet_rows = fetch_rows_from_csv

if __name__ == "__main__":
    server.mcp.run()
