# Email Attachment Auto-Responder

A small Python service that watches an IMAP inbox, saves permitted attachments, and sends an acknowledgment to the sender. It grew from a college email automation script into a safer, testable command-line project.

## How it works

```text
Unread inbox mail
    → Parse sender and MIME attachments
    → Save permitted files to attachments/
    → Send acknowledgment when at least one file was saved
    → Record completion in SQLite and mark the message read
```

The watcher scans every 60 seconds by default. It fetches no message content when the inbox has no unread mail. Each scan opens a fresh IMAP connection, so a failed connection can be retried on the next scan. Press `Ctrl+C` to stop.

## Requirements

- Python 3.11 or newer
- An email account with IMAP and SMTP access and a provider-supported app password or equivalent credential
- Network access to the configured mail servers

The application uses only the Python standard library. Gmail IMAP and SMTP hosts are the defaults; other providers can be configured through environment variables.

## Quick start

From the project directory, create an environment and install the command:

**PowerShell**

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e .
$env:EMAIL_ACCOUNT = "you@example.com"
$env:EMAIL_APP_PASSWORD = "your-new-app-password"
email-auto-responder
```

**Windows Command Prompt (`cmd`)**

```bat
python -m venv .venv
.venv\Scripts\activate.bat
python -m pip install -e .
set "EMAIL_ACCOUNT=you@example.com"
set "EMAIL_APP_PASSWORD=your-new-app-password"
email-auto-responder
```

You can also run `python a.py` from the project directory without installing the command. Environment variables set in a terminal last for that terminal session. The app does not load `.env` files automatically; [`.env.example`](.env.example) lists the available settings. Never commit credentials or paste them into an issue or screenshot.

## Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `EMAIL_ACCOUNT` | Required | Mailbox address used for IMAP and SMTP |
| `EMAIL_APP_PASSWORD` | Required | Credential for that mailbox |
| `IMAP_HOST` | `imap.gmail.com` | Incoming mail server |
| `SMTP_HOST` | `smtp.gmail.com` | Outgoing mail server |
| `SMTP_PORT` | `465` | SMTP over TLS port |
| `ATTACHMENT_DIR` | `attachments` | Local download folder |
| `STATE_DB` | `data/state.sqlite3` | SQLite completion record |
| `MAX_ATTACHMENT_BYTES` | `10485760` | Maximum size per attachment (10 MiB) |
| `ALLOWED_EXTENSIONS` | `.pdf,.png,.jpg,.jpeg,.txt,.docx` | Comma-separated allowed filename extensions |

`attachments/` and `data/` are ignored by Git because email content and processing records may be private.

## Change the acknowledgment

Edit [`email_automation/responder.py`](email_automation/responder.py). The text sent to the sender is the string passed to `reply.set_content(...)` inside `send_acknowledgement()`:

```python
reply.set_content("Your message and attachment were received. We will reply soon.")
```

Change that string to your preferred message, save the file, and restart the running watcher. The reply subject is `Re: ` followed by the incoming subject; the `In-Reply-To` and `References` headers keep the conversation threaded when the incoming mail has a message ID. The app sends an acknowledgment only when it saves at least one permitted attachment.

## Run modes

```text
email-auto-responder                Watch continuously; scan every 60 seconds
email-auto-responder --interval 30  Scan every 30 seconds
email-auto-responder --once         Scan once and exit
email-auto-responder --verbose      Include empty-scan diagnostics
```

Use `--once` with an operating-system scheduler if you prefer a scheduled process. The normal watcher must remain running to catch new mail.

## Attachment and failure behavior

- Only unread inbox messages are searched. A new email is picked up on the next scan.
- Supported extensions are checked case-insensitively. Filenames are sanitized and prefixed with the mailbox UID to avoid path traversal and ordinary name collisions.
- Unsupported, unnamed, and oversized attachments are skipped with a warning. Other permitted attachments in the same email are still saved.
- An email with no saved attachment is marked read without a reply. Mail from the configured account and common automated mail are skipped.
- If downloading or sending fails, the message remains unread for a later retry. A completed message is also recorded in SQLite so a restart normally does not repeat its reply.

SMTP delivery and the SQLite write are separate operations. A crash between them may cause a duplicate acknowledgment on retry. Attachment checks are basic safeguards, not malware scanning; use a dedicated mailbox and handle received files carefully.

## Test

```powershell
python -m unittest discover -s tests -v
```

The tests use local MIME messages and mocked mail servers. They cover parsing, safe file storage, empty scans, retry behavior, mixed attachment types, and a clean `Ctrl+C` shutdown. They do not send real email. A live test has also confirmed that a PDF and JPG were saved and an acknowledgment was received.

## Project structure

```text
email_automation/
  cli.py          Command-line watcher and run modes
  config.py       Environment-based settings
  mail_client.py  IMAP search and processing flow
  parser.py       MIME and sender parsing
  attachments.py  Safe local file storage
  responder.py    SMTP acknowledgment text and headers
  state.py        SQLite completion records
tests/            Offline automated tests
a.py              Compatibility entry point
```
