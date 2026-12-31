# AutoCalendar AI: Autonomous Email-to-Calendar Assistant

AutoCalendar AI scans unread emails, extracts event and deadline details with Google Gemini, and creates matching events in Google Calendar. It includes a FastAPI app for Google OAuth and a separate background worker.

---

## Key Features

- **Gemini Event Extraction:** Uses dynamic date and time context with a few-shot prompt to convert relative dates such as “this Friday” or “the 17th of this month” into ISO-8601 timestamps, along with event titles and venues.
- **Idempotent Background Worker:** A Python polling loop checks the seven newest unread messages per connected account. MongoDB tracks message state, and deterministic Calendar event IDs help avoid duplicate events when processing retries.
- **Contextual Event Titling:** Uses the email subject and body to create descriptive titles, such as “CS-302 Midterm Exam” instead of a generic “Exam.”
- **Multi-User Google OAuth:** Connects multiple Google accounts and encrypts OAuth token records before storing them in MongoDB.
- **Junk and Non-Event Filtering:** Skips selected subject keywords such as `newsletter`, `receipt`, and `invoice`; Gemini can return `Unknown` when an email has no actionable event. Invalid dates and past events are also skipped.
- **Calendar Event Creation:** Creates one-hour events with the extracted venue and popup reminders 30 minutes and 24 hours before.

---

## Demo & Screenshots

### 1. Landing Page

![AutoCalendar AI landing page](docs/images/login-screen.png)

### 2. Google OAuth Authentication

![Successful Google OAuth connection](docs/images/successful-auth.png)

### 3. Dashboard and Background Worker

![AutoCalendar AI dashboard](docs/images/system-dashboard.png)

![Background worker processing email](docs/images/console-logs-worker.png)

### 4. Calendar Events

| Student design showcase | Scholarship interview preparation |
|:---:|:---:|
| ![Student design showcase event](docs/images/calendar-result-1.png) | ![Scholarship interview preparation event](docs/images/calendar-result-2.png) |

---

## System Architecture & Data Flow

```mermaid
flowchart LR
    OAuth[FastAPI OAuth] -->|encrypted account tokens| DB[(MongoDB)]
    Gmail[Gmail API] -->|unread messages| Worker[Background Worker]
    Worker -->|subject and body| Gemini[Google Gemini]
    Gemini -->|title, timestamp, venue| Worker
    Worker -->|validated event| Calendar[Google Calendar API]
    Worker <-->|processing state and heartbeat| DB
```

1. A user connects a Google account through the FastAPI app.
2. The worker fetches unread Gmail messages and checks MongoDB processing records.
3. Gemini extracts the event title, start time, and venue.
4. The worker validates the timestamp and creates a Calendar event.
5. MongoDB records the processing result and Calendar event ID.

---

## Tech Stack

| Component | Technology | Purpose |
| --- | --- | --- |
| Language | Python 3.10+ | Application and worker runtime |
| Database | MongoDB, PyMongo | User accounts and processing records |
| AI inference | Google Gemini | Email event extraction |
| External APIs | Gmail API, Google Calendar API | Read mail and create events |
| Web and authentication | FastAPI, Google OAuth 2.0 | Account connection and dashboard |

---

## Project Structure

```text
autocalendar-ai/
├── app.py                    # FastAPI app and OAuth routes
├── config/
│   ├── credentials.json      # Local Google OAuth client file; do not commit
│   └── settings.py           # Environment settings and OAuth scopes
├── docs/images/              # README screenshots
├── src/
│   ├── calendar_engine.py    # Google Calendar integration
│   ├── database_mgr.py       # MongoDB and encrypted token storage
│   ├── gmail_engine.py       # Gmail polling and email body extraction
│   ├── parser_engine.py      # Gemini prompt and response parsing
│   ├── utils.py              # Date and output helpers
│   └── worker.py             # Background polling process
├── static/index.html         # Landing page
├── .env.example              # Environment variable template
├── requirements.txt
└── README.md
```

---

## Local Setup

### Prerequisites

- Python 3.10 or newer
- MongoDB, local or MongoDB Atlas
- Google Cloud project with Gmail and Calendar APIs enabled
- Google OAuth Web application credentials
- Gemini API key

### Installation

```powershell
git clone https://github.com/shwetavhannure/autocalender-ai.git
cd autocalender-ai
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

On macOS or Linux, activate the environment with `source venv/bin/activate`.

### Environment Setup

Create `.env` in the project root using `.env.example` as a template:

```env
GEMINI_API_KEY=your_gemini_api_key
LLM_MODEL_NAME=gemini-3.8-flash
MONGO_URI=mongodb://localhost:27017/
TOKEN_ENCRYPTION_KEY=your_fernet_key
POLLING_INTERVAL_SECONDS=300
MAX_EMAILS_PER_POLL=7
TIMEZONE=Asia/Kolkata
HOST=127.0.0.1
PORT=8000
```

Generate a Fernet key with:

```powershell
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Keep the same encryption key across restarts. Place the Google OAuth client file at `config/credentials.json`. Keep both that file and `.env` private. Existing users may need to reconnect to grant the app Gmail `gmail.modify` access.

### Run

Start the web app in one terminal:

```powershell
python app.py
```

Connect a Google account at `http://localhost:8000`. In a second terminal, start the worker:

```powershell
python -m src.worker
```

The worker processes unread mail for connected accounts at the configured polling interval.
