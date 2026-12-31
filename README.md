# AutoCalendar AI

AutoCalendar AI connects a Google account, checks unread Gmail messages, extracts event details with Google Gemini, and creates matching events in Google Calendar. It includes a FastAPI OAuth/dashboard app and a separate polling worker.

The worker fetches up to 100 unread Gmail messages per account per cycle, follows Gmail pagination up to that cap, and marks successfully processed or intentionally skipped messages as read. Events whose extracted start time has already passed are skipped. Failed Calendar writes remain unread and are retried.

## Demo

### Connect a Google account

![AutoCalendar AI login page](docs/images/login-screen.png)

![Successful Google OAuth connection](docs/images/successful-auth.png)

### Dashboard and worker

![AutoCalendar AI dashboard](docs/images/system-dashboard.png)

![Worker console processing email events](docs/images/console-logs-worker.png)

### Events created in Google Calendar

| Placement drive registration | Capstone project review |
|:---:|:---:|
| ![Placement drive registration event](docs/images/calendar-result-1.png) | ![Capstone project review event](docs/images/calendar-result-2.png) |

## Features

- **Email event extraction:** Sends the email subject and up to 2,000 characters of plain-text or HTML-derived body text to the configured Gemini model. The prompt supplies the current date and time; dates without a time default to 23:59 for deadlines and 09:00 for other events.
- **Google OAuth:** Users authorize Gmail read/modify access and Google Calendar access. The callback stores encrypted token information in MongoDB.
- **Calendar event creation:** Creates one-hour events on the user's primary calendar, with the extracted venue and reminders 30 minutes and one day before.
- **Duplicate and retry protection:** MongoDB atomically claims messages, records processing outcomes, and uses a unique compound index. Calendar event IDs are derived from the user and Gmail message ID, so a retry after a database interruption reuses the same Calendar event.
- **Basic subject filtering:** Skips subjects containing `newsletter`, `receipt`, `invoice`, `unsubscribed`, or `password reset`.
- **Credential protection:** OAuth token records are encrypted before they are stored in MongoDB. Existing plaintext token records are migrated when the worker first reads them.
- **Worker health reporting:** The worker writes heartbeat, model, cycle counts, and errors to MongoDB; the dashboard shows the reported status.
- **FastAPI pages:** Serves the account connection page, OAuth callback, and dashboard.

## How it works

```text
Google OAuth -> FastAPI app -> MongoDB (account tokens)
                                   ^
                                   |
Gmail API -> polling worker -> Gemini extraction -> Google Calendar API
                    |
                    +-> MongoDB (processed message IDs)
```

1. A user connects their Google account through the FastAPI app.
2. The OAuth callback stores the account email and token information in MongoDB.
3. The worker reads active account records and fetches up to 100 unread Gmail messages per account, following Gmail page tokens.
4. Previously processed message IDs and matching spam-like subjects are skipped. Gemini/API failures remain retryable.
5. Gemini extracts the event title, start time, and venue. Messages without a usable title, with an invalid date, or whose event date has passed are recorded as skipped.
6. The worker validates the timestamp, creates a one-hour event in the primary Google Calendar with a deterministic event ID, records the outcome, and marks terminal messages as read.

## Technology

| Area | Technology |
| --- | --- |
| Web app | Python, FastAPI, Uvicorn |
| Email and calendar | Gmail API, Google Calendar API, Google OAuth 2.0 |
| Event extraction | Google Gemini via the Google Gen AI Python SDK |
| Persistence | MongoDB with PyMongo; OAuth tokens encrypted with Fernet |

## Project layout

```text
.
├── app.py                    # FastAPI app and Google OAuth routes
├── config/
│   └── settings.py           # Environment configuration and OAuth scopes
├── docs/images/              # README screenshots
├── src/
│   ├── calendar_engine.py    # Google Calendar event creation
│   ├── database_mgr.py       # MongoDB account and processing records
│   ├── gmail_engine.py       # Gmail message retrieval
│   ├── parser_engine.py      # Gemini prompt and response parsing
│   ├── utils.py              # Prompt context and date helpers
│   └── worker.py             # Background polling loop
├── static/
│   └── index.html            # Landing page
├── requirements.txt
└── README.md
```

## Setup

### Requirements

- Python 3.10 or newer
- A MongoDB instance, such as MongoDB Atlas
- A Google Cloud project with the Gmail API and Google Calendar API enabled
- OAuth client credentials configured for the local callback `http://localhost:8000/callback`
- A Gemini API key
- A Fernet encryption key for OAuth tokens

### Install

```powershell
git clone https://github.com/shwetavhannure/autocalender-ai.git
cd autocalender-ai
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

On macOS or Linux, activate the virtual environment with `source venv/bin/activate`.

### Configure

Create a `.env` file in the project root:

```env
GEMINI_API_KEY=your_gemini_api_key
LLM_MODEL_NAME=gemini-3.8-flash
MONGO_URI=mongodb://localhost:27017/
TOKEN_ENCRYPTION_KEY=your_fernet_key
POLLING_INTERVAL_SECONDS=300
WORKER_HEARTBEAT_TIMEOUT_SECONDS=600
TIMEZONE=Asia/Kolkata
HOST=127.0.0.1
PORT=8000
```

Generate the encryption key once with `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"` and store it in `.env`. Keep the same key across restarts and back it up securely; changing or losing it makes stored OAuth tokens unreadable. This release requests Gmail `gmail.modify` access so it can mark completed messages as read. Existing users must reconnect through Google OAuth to grant the updated scope.

Place your Google OAuth **Web application** client file at `config/credentials.json`. Ensure its authorized redirect URI matches `http://localhost:8000/callback`. Keep `.env` and `config/credentials.json` private; neither belongs in a public repository.

The database name is currently set in `src/database_mgr.py` to `deadline_tracker`.

### Run

Open two terminals in the project directory and activate the virtual environment in each.

Terminal 1 — start the web app:

```powershell
python app.py
```

Open `http://localhost:8000` and connect a Google account.

Terminal 2 — start the background worker:

```powershell
python -m src.worker
```

The worker must be running separately from the web app for automatic processing to continue. Stop it with `Ctrl+C`.

## Remaining improvements

- **Smarter event filtering:** Current filtering uses subject keywords and Gemini extraction. A dedicated event/non-event classifier and a review queue could reduce false positives and missed events.
- **OAuth state storage for multiple app instances:** OAuth state and PKCE verifier values currently live in process memory. Move them to a shared short-lived store before running multiple web instances.
- **Automated coverage:** Add mocked tests for date parsing, Gmail pagination, retry behavior, token migration, and Calendar conflict recovery.
- **Production deployment hardening:** Use HTTPS, configure a production redirect URI, and manage encryption keys with a secret manager.

The requirements file includes the Google Gen AI SDK used by the parser. The worker and dashboard are separate processes; run both for the full application flow.

## License

No license is currently specified. Add a `LICENSE` file before presenting this repository as open source.
