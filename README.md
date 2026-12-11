# MCP Lead Follow-Up Assistant

A small local MCP server that lets Claude check a Google Sheets lead tracker, find leads you haven't contacted in a while, and save follow-up emails as **Gmail drafts**. It never sends email. You read each draft and press Send yourself.

Companion code for the article *Build a Lead Follow-Up Assistant with Claude and an MCP Server for Google Sheets*.

## How it works

![Diagram: Claude talks to the Python MCP server over stdio; the server reads Google Sheets with a read-only scope and saves Gmail drafts with a compose-only scope](docs/images/architecture.png)

```
Claude Desktop / Claude Code
        │  MCP over stdio
        ▼
Python MCP server (server.py)
  ├── list_stale_leads    → Google Sheets (read-only)
  ├── get_lead            → Google Sheets (read-only)
  └── create_gmail_draft  → Gmail (compose-only, drafts only)
```

| Tool | What it does |
| --- | --- |
| `list_stale_leads(days=7)` | Lists active leads with no contact in `days` days. Returns only name, company, status and days since contact, so Claude doesn't load the whole sheet. Skips leads marked `closed`, `won` or `lost`. |
| `get_lead(name)` | Returns one lead's full row, including email and notes. Returns an error if the lead has no email. |
| `create_gmail_draft(to_email, subject, body)` | Saves a plain-text draft in Gmail. It cannot send. |

## Requirements

- Python 3.10 or newer
- A Google account
- Claude Desktop or Claude Code

## Try it without Google

You can see the tools work before you set up any Google access. The demo runs the real `server.py` tools over MCP (stdio), but reads leads from `sample_leads.csv` (fictional test data) instead of Google Sheets. `create_gmail_draft` is not called in the demo, because it needs Gmail.

```bash
pip install -r requirements.txt
python demo/run_demo.py
```

To use your own CSV with the same columns, set `LEADS_CSV_PATH=/path/to/leads.csv`.

Output from a real run of the demo:

![Terminal output of demo/run_demo.py: the three tools and list_stale_leads returning four leads](docs/images/demo-list-stale-leads.png)

![Terminal output of get_lead for one lead with an email and one without, plus the server log](docs/images/demo-get-lead-and-log.png)

## Setup

### 1. Install

```bash
git clone https://github.com/wtfmangs/mcp-lead-followup.git
cd mcp-lead-followup
python -m venv .venv
source .venv/bin/activate   # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

`requirements.txt` pins the MCP Python SDK below 2.0, because version 2 renamed `FastMCP` and this server uses the 1.x API.

### 2. Google Cloud

1. In Google Cloud Console, create a project and enable the **Google Sheets API** and the **Gmail API**.
2. Set up the OAuth consent screen as **External**, leave it in **Testing**, and add your own Gmail address as a test user.
3. Under **Credentials**, create an **OAuth client ID** of type **Desktop app** and download the JSON file as `credentials.json`.

The server asks for only two scopes:

| Scope | Allows | Doesn't allow |
| --- | --- | --- |
| `spreadsheets.readonly` | Reading your sheet | Changing or deleting rows |
| `gmail.compose` | Creating drafts | Reading your inbox or deleting mail |

### 3. Test sheet

Create a Google Sheet with a tab named `Leads`, and import `sample_leads.csv` from this repo (File → Import). The headers in `A1:F1` must be:

`name, company, email, last_contact_date, status, notes`

Dates use `YYYY-MM-DD`. Use made-up leads only, never real client data. The sample file is all fictional.

Copy the spreadsheet ID from the sheet's URL: it's the long string between `/d/` and `/edit`.

### 4. Environment variables

| Variable | Required | Default |
| --- | --- | --- |
| `LEADS_SPREADSHEET_ID` | Yes | none |
| `LEADS_SHEET_RANGE` | No | `Leads!A1:F` |
| `GOOGLE_CREDENTIALS_PATH` | No | `credentials.json` |
| `GOOGLE_TOKEN_PATH` | No | `token.json` |

### 5. Sign in once

```bash
export LEADS_SPREADSHEET_ID=your_test_spreadsheet_id
python server.py --auth
```

A browser window opens for Google sign-in. When it's done, `token.json` is saved next to the server (or at `GOOGLE_TOKEN_PATH`).

### 6. Connect to Claude Desktop

Add this to `claude_desktop_config.json`, using full paths:

```json
{
  "mcpServers": {
    "lead-followup": {
      "command": "/path/to/mcp-lead-followup/.venv/bin/python",
      "args": ["/path/to/mcp-lead-followup/server.py"],
      "env": {
        "LEADS_SPREADSHEET_ID": "your_test_spreadsheet_id",
        "GOOGLE_CREDENTIALS_PATH": "/path/to/credentials.json",
        "GOOGLE_TOKEN_PATH": "/path/to/token.json"
      }
    }
  }
}
```

On Windows, the Python path is `.venv\Scripts\python.exe`.

Restart Claude Desktop, open a new chat and ask:

> Which leads need a follow-up this week? Draft a note for each.

Claude calls `list_stale_leads`, then `get_lead` for each one, then `create_gmail_draft`. Open Gmail, check the drafts and send the ones you want.

## Safety notes

- **Drafts only.** No tool can send email.
- **Smallest scopes.** Read-only Sheets and compose-only Gmail.
- **Secrets stay local.** `credentials.json` and `token.json` are in `.gitignore`. Never commit them.
- **Logs go to stderr.** MCP uses stdout for its messages, so the server logs every tool call to stderr and never uses `print()` while running.
- **Test data first.** Try it on a sheet of made-up leads before pointing it at real ones.

Before using this for a real business, add:

- a duplicate check so running the prompt twice doesn't create the same drafts again
- a cap on drafts per run
- a lasting audit log of every tool call and draft ID

## Troubleshooting

- **`KeyError: 'LEADS_SPREADSHEET_ID'`**: set the environment variable, or add it under `env` in the Claude config.
- **Access blocked during sign-in**: add your Gmail address as a test user on the OAuth consent screen.
- **A lead is skipped**: check that `last_contact_date` is `YYYY-MM-DD` and the status isn't `closed`, `won` or `lost`.
- **Claude doesn't see the tools**: use full paths in the config and restart Claude Desktop.

## Ideas for next steps

- Swap Google Sheets for a CRM such as HubSpot or Pipedrive
- Run it every Monday morning so drafts are waiting
- Trace each tool call with OpenTelemetry to see where time goes
