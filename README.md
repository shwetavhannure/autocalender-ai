# AutoCalendar AI: Autonomous Email-to-Calendar Assistant

AutoCalendar AI connects Google accounts, scans unread Gmail messages, extracts event and deadline details with Google Gemini, and creates matching events in Google Calendar. It includes a FastAPI OAuth/dashboard app and a separate background polling worker.

---

## Key Features

- **Gemini event extraction:** Sends an email subject and up to 2,000 characters of body text to Google Gemini with the current date and time, then extracts an event title, ISO-8601 start time, and venue.
- **Unread-mail polling:** Checks the 7 newest unread messages per connected account during each polling cycle by default. Set `MAX_EMAILS_PER_POLL` to adjust the batch size.
- **Deadline handling:** Skips messages without actionable event details, invalid timestamps, or event dates that have already passed. Deadlines without a stated time default to 11:59 PM; other events default to 9:00 AM.
- **Duplicate protection and retries:** MongoDB tracks processing status. A deterministic Google Calendar event ID helps a retry recover an event created before a database write failed.
- **Multi-user Google OAuth:** Users connect accounts through Google OAuth. OAuth token records are encrypted before they are stored in MongoDB.
- **Basic junk filtering:** Skips subjects containing `newsletter`, `receipt`, `invoice`, `unsubscribed`, or `password reset`.
- **Worker status dashboard:** The worker reports its heartbeat, configured Gemini model, cycle counts, and latest error to MongoDB for the dashboard.
- **Calendar reminders:** New events are one hour long and include popup reminders 30 minutes and 24 hours before the event.

---

## Demo & Screenshots

### 1. Landing Page & Google OAuth

![AutoCalendar AI login page](docs/images/login-screen.png)

### 2. Successful Authentication

![Successful Google OAuth connection](docs/images/successful-auth.png)

### 3. Dashboard and Background Worker

![AutoCalendar AI dashboard](docs/images/system-dashboard.png)

![Worker console processing email events](docs/images/console-logs-worker.png)

### 4. Calendar Events

| Student design showcase | Scholarship interview preparation |
|:---:|:---:|
| ![Student design showcase event](docs/images/calendar-result-1.png) | ![Scholarship interview preparation event](docs/images/calendar-result-2.png) |

---

## System Architecture & Data Flow

```text
[ Gmail API ] -> [ Background Worker ] -> [ Subject Filter ]
                         |                       |
                   [ MongoDB ]             [ Gemini API ]
                         |                       |
                         +------ [ Google Calendar ]
```

1. A user connects a Google account through the FastAPI app.
2. The OAuth callback stores encrypted account token information in MongoDB.
3. The worker polls connected accounts and fetches the newest `MAX_EMAILS_PER_POLL` unread Gmail messages per account per cycle.
4. Previously handled messages and matching subject keywords are filtered using MongoDB state and the subject filter.
5. Gemini extracts the event title, start time, and venue. The worker validates the timestamp and skips events that are already past.
6. The worker creates a one-hour event in the user's primary Google Calendar and records the outcome and event ID in MongoDB.

---

## Tech Stack

| Component | Technology | Purpose |
| --- | --- | --- |
| Language | Python 3.10+ | Application and worker runtime |
| Web app | FastAPI, Uvicorn | Landing page, OAuth routes, and dashboard |
| Database | MongoDB, PyMongo | User records, encrypted OAuth tokens, processing state, and worker health |
| AI inference | Google Gemini via Google Gen AI Python SDK | Extract event details from email text |
| External APIs | Gmail API, Google Calendar API | Read messages and create calendar events |
| Authentication | Google OAuth 2.0 | Per-user Google account authorization |
| Token encryption | Fernet via `cryptography` | Encrypt OAuth token records before MongoDB storage |

---

## Project Structure

```text
autocalendar-ai/
├── app.py                    # FastAPI app and Google OAuth routes
├── config/
│   ├── credentials.json      # Local Google OAuth client file (do not commit)
│   └── settings.py           # Environment configuration and OAuth scopes
├── docs/images/              # README screenshots
├── src/
│   ├── calendar_engine.py    # Google Calendar event creation
│   ├── database_mgr.py       # MongoDB records, token encryption, and worker status
│   ├── gmail_engine.py       # Gmail polling and message-body extraction
│   ├── parser_engine.py      # Gemini prompt and response parsing
│   ├── utils.py              # Timestamp validation and prompt context
│   └── worker.py             # Background polling process
├── static/
│   └── index.html            # Landing page
├── .env.example              # Environment variable template
├── requirements.txt          # Python dependencies
└── README.md
```

---

## Local Setup Instructions

### 1. Prerequisites

- Python 3.10 or newer
- A MongoDB instance, local or MongoDB Atlas
- A Google Cloud project with the Gmail API and Google Calendar API enabled
- A Google OAuth **Web application** client with redirect URI `http://localhost:8000/callback`
- A Gemini API key

### 2. Installation

```powershell
git clone https://github.com/shwetavhannure/autocalender-ai.git
cd autocalender-ai
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

On macOS or Linux, activate the virtual environment with `source venv/bin/activate`.

### 3. Environment Setup

Create a `.env` file in the project root using `.env.example` as a template:

```env
GEMINI_API_KEY=your_gemini_api_key
LLM_MODEL_NAME=gemini-3.8-flash
MONGO_URI=mongodb://localhost:27017/
TOKEN_ENCRYPTION_KEY=your_fernet_key
POLLING_INTERVAL_SECONDS=300
MAX_EMAILS_PER_POLL=7
WORKER_HEARTBEAT_TIMEOUT_SECONDS=600
TIMEZONE=Asia/Kolkata
HOST=127.0.0.1
PORT=8000
```

Generate a Fernet key once with:

```powershell
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Store the generated key as `TOKEN_ENCRYPTION_KEY` in `.env`. Keep the same key across restarts and back it up securely; losing or changing it makes stored OAuth tokens unreadable. Keep `.env` and `config/credentials.json` private and out of Git.

The database name is set to `deadline_tracker` in `src/database_mgr.py`. The app requests Gmail `gmail.modify` access to mark handled unread messages as read. Existing users need to reconnect through Google OAuth to grant this scope.

### 4. Run the Application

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

The worker runs separately from the web app. Stop either process with `Ctrl+C`.
