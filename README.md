# AutoCalendar AI

AutoCalendar AI connects a Google account, checks recent Gmail messages, extracts event details with Google Gemini, and creates matching events in Google Calendar. It includes a FastAPI OAuth/dashboard app and a separate polling worker.

> **Current behavior:** The worker checks up to the seven most recent Gmail messages for each connected account; it does not request only unread messages. See [Future improvements](#future-improvements) for planned reliability enhancements.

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

- **Email event extraction:** Sends the email subject and up to 2,000 characters of body text to the configured Gemini model. The prompt supplies the current date and time and asks for an event title, ISO-formatted start time, and venue.
- **Google OAuth:** Users authorize Gmail read access and Google Calendar access. The callback stores the returned token information in MongoDB.
- **Calendar event creation:** Creates one-hour events on the user's primary calendar, with the extracted venue and reminders 30 minutes and one day before.
- **Duplicate tracking:** MongoDB records processed message IDs per user and uses a unique compound index to avoid processing the same message again.
- **Basic subject filtering:** Skips subjects containing `newsletter`, `receipt`, `invoice`, `unsubscribed`, or `password reset`.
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
3. The worker reads active account records and fetches up to seven recent Gmail messages per account.
4. Previously processed message IDs and matching spam-like subjects are skipped.
5. Gemini extracts the event title, start time, and venue. Messages without a usable title or date are skipped.
6. The worker creates a one-hour event in the primary Google Calendar and records the message ID after successful creation.

## Technology

| Area | Technology |
| --- | --- |
| Web app | Python, FastAPI, Uvicorn |
| Email and calendar | Gmail API, Google Calendar API, Google OAuth 2.0 |
| Event extraction | Google Gemini via the Google Gen AI Python SDK |
| Persistence | MongoDB with PyMongo |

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
POLLING_INTERVAL_SECONDS=300
TIMEZONE=Asia/Kolkata
HOST=127.0.0.1
PORT=8000
```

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

## Future improvements

- **Retrieve unread mail reliably:** Add an explicit Gmail `UNREAD` query and pagination so messages beyond the seven-message batch are eventually processed.
- **Improve event filtering:** Expand beyond the current subject keyword list with event-versus-non-event classification, while keeping a review path for uncertain results.
- **Validate extracted dates:** Parse and validate Gemini's timestamp before creating an event. Reject invalid or ambiguous dates for review instead of silently using the configured fallback date.
- **Protect stored credentials:** Add application-level encryption for OAuth tokens, and review token access and rotation for the deployment environment.
- **Show live system health:** Replace the dashboard's static worker status and model label with values reported by the running worker and application configuration.
- **Add operational visibility:** Record processing outcomes and errors, and expose useful health information so missed messages and failed calendar writes are easier to diagnose.
- **Make event creation safer:** Store the created Calendar event ID alongside the processed email record, and use it to recover cleanly if the worker stops between calendar creation and database tracking.
- **Add automated coverage:** Test date parsing, message filtering, duplicate handling, and Calendar API failures using mocked external services.

The requirements file includes the Google Gen AI SDK used by the parser. The worker and dashboard are separate processes; run both for the full application flow.

## License

No license is currently specified. Add a `LICENSE` file before presenting this repository as open source.
