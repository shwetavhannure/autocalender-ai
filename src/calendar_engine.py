import datetime
from hashlib import sha256
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from config.settings import settings
from src.utils import normalize_iso_datetime

class CalendarEngine:
    def __init__(self, credentials):
        """Use the same credentials object as Gmail so token refreshes stay in sync."""
        self.credentials = (
            credentials
            if isinstance(credentials, Credentials)
            else Credentials.from_authorized_user_info(credentials)
        )
        self.service = build('calendar', 'v3', credentials=self.credentials, cache_discovery=False)

    def inject_event(self, summary: str, iso_start_str: str, venue: str, idempotency_key: str = "") -> str:
        """Injects calendar event blocks complete with a 4-tier alarm matrix."""
        start_dt = normalize_iso_datetime(iso_start_str)
        end_dt = start_dt + datetime.timedelta(hours=1) # 1-hour event duration default

        event_payload = {
            'summary': summary,
            'location': venue,
            'description': 'Event Registered Automatically by AutoCalendar AI',
            'start': {
                'dateTime': start_dt.isoformat(),
                'timeZone': settings.TIMEZONE,
            },
            'end': {
                'dateTime': end_dt.isoformat(),
                'timeZone': settings.TIMEZONE,
            },
            'reminders': {
                'useDefault': False,
                'overrides': [
                    {'method': 'popup', 'minutes': 30},     # 30 Minutes Before
                    {'method': 'popup', 'minutes': 1440},   # 24 Hours Before
                ],
            },
        }
        if idempotency_key:
            # Calendar event IDs use a restricted alphabet; hexadecimal is compatible.
            event_payload["id"] = sha256(idempotency_key.encode("utf-8")).hexdigest()

        try:
            created_event = self.service.events().insert(calendarId='primary', body=event_payload).execute()
            return created_event.get('id')
        except HttpError as error:
            if error.resp.status == 409 and idempotency_key:
                event_id = event_payload["id"]
                try:
                    existing = self.service.events().get(calendarId="primary", eventId=event_id).execute()
                    return existing.get("id")
                except HttpError:
                    pass
            print(f"Google Calendar Pipeline Injection Aborted: {error}")
            return None
