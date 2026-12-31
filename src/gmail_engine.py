import base64
from html.parser import HTMLParser
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build


class _HTMLTextExtractor(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.text = []

    def handle_data(self, data):
        if data.strip():
            self.text.append(data.strip())


class GmailEngine:
    def __init__(self, credentials):
        self.credentials = (
            credentials
            if isinstance(credentials, Credentials)
            else Credentials.from_authorized_user_info(credentials)
        )
        self.service = build("gmail", "v1", credentials=self.credentials, cache_discovery=False)

    def fetch_unread_messages(self, max_messages: int = 100) -> list:
        """Fetch unread messages, following Gmail page tokens up to the per-cycle cap."""
        messages = []
        page_token = None
        while len(messages) < max_messages:
            page_size = min(100, max_messages - len(messages))
            results = self.service.users().messages().list(
                userId="me",
                q="is:unread",
                maxResults=page_size,
                pageToken=page_token,
            ).execute()
            messages.extend(results.get("messages", []))
            page_token = results.get("nextPageToken")
            if not page_token:
                break

        email_list = []
        for msg_meta in messages[:max_messages]:
            msg_id = msg_meta['id']
            message = self.service.users().messages().get(userId='me', id=msg_id, format='full').execute()

            headers = message.get('payload', {}).get('headers', [])
            subject = self._get_header_value(headers, "Subject")
            sender = self._get_header_value(headers, "From")
            date = self._get_header_value(headers, "Date")

            body = self._extract_body(message.get('payload', {}))

            email_list.append({
                "id": msg_id,
                "subject": subject,
                "sender": sender,
                "date": date,
                "body": body
            })
        return email_list

    def mark_as_read_many(self, message_ids: list[str]):
        """Mark a group of handled messages as read with one Gmail API request."""
        if not message_ids:
            return
        self.service.users().messages().batchModify(
            userId="me",
            body={"ids": message_ids, "removeLabelIds": ["UNREAD"]},
        ).execute()

    def _get_header_value(self, headers: list, name: str) -> str:
        for header in headers:
            if header['name'].lower() == name.lower():
                return header['value']
        return "Unknown"

    def _extract_body(self, payload: dict) -> str:
        """Prefer plain text, with a readable fallback for HTML-only messages."""
        plain_parts = []
        html_parts = []

        def visit(part):
            data = part.get("body", {}).get("data")
            mime_type = part.get("mimeType", "")
            if data:
                decoded = base64.urlsafe_b64decode(data).decode("utf-8", errors="ignore")
                if mime_type == "text/plain":
                    plain_parts.append(decoded)
                elif mime_type == "text/html":
                    html_parts.append(decoded)
            for child in part.get("parts", []):
                visit(child)

        visit(payload)
        if plain_parts:
            return "\n".join(plain_parts)
        if html_parts:
            extractor = _HTMLTextExtractor()
            for html in html_parts:
                extractor.feed(html)
            return " ".join(extractor.text)
        return ""
