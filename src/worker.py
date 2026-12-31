import json
import time
import datetime
from zoneinfo import ZoneInfo

from google.oauth2.credentials import Credentials

from config.settings import settings
from src.calendar_engine import CalendarEngine
from src.database_mgr import DatabaseManager
from src.gmail_engine import GmailEngine
from src.parser_engine import ParserEngine
from src.utils import normalize_iso_datetime


SPAM_KEYWORDS = ("newsletter", "receipt", "invoice", "unsubscribed", "password reset")


def run_worker_loop():
    print("🔄 BACKGROUND WORKER PROCESS DEPLOYED - AUTOMATED MONITORING ACTIVE")
    print("---------------------------------------------------------------------")
    db = DatabaseManager()
    parser = ParserEngine()

    while True:
        cycle_started = time.time()
        processed_count = 0
        skipped_count = 0
        failed_count = 0
        cycle_error = None
        try:
            db.update_worker_status(
                status="running",
                model=settings.LLM_MODEL_NAME,
                cycle_started_at=cycle_started,
                last_error=None,
            )
            active_users = db.get_all_active_users()
            print(f"\n[Polling Sync] Scanning mailboxes for {len(active_users)} active profile(s)...")

            for user in active_users:
                user_email = user["email"]
                credentials = Credentials.from_authorized_user_info(user["token_info"])
                gmail = GmailEngine(credentials)
                calendar = CalendarEngine(credentials)

                try:
                    emails = gmail.fetch_unread_messages(max_messages=settings.MAX_EMAILS_PER_POLL)
                except Exception as exc:
                    failed_count += 1
                    cycle_error = str(exc)[:1000]
                    print(f"Gmail fetch failed for {user_email}: {exc}")
                    continue

                handled_message_ids = []
                for email_data in emails:
                    email_id = email_data["id"]
                    if not db.claim_email(user_email, email_id):
                        existing = db.get_email_record(user_email, email_id)
                        if existing and (
                            existing.get("status") in {"processed", "skipped"}
                            or existing.get("processed_at") is not None
                        ):
                            handled_message_ids.append(email_id)
                        continue

                    subject = email_data.get("subject", "")
                    print(f"### Processing email message '{subject}' for user context: {user_email}")
                    try:
                        if any(keyword in subject.lower() for keyword in SPAM_KEYWORDS):
                            db.finish_email(
                                user_email, email_id, "skipped", reason="subject_keyword_filter", subject=subject
                            )
                            skipped_count += 1
                            handled_message_ids.append(email_id)
                            continue

                        parsed = parser.extract_event_details(
                            email_body=email_data.get("body", ""), subject=subject
                        )
                        if (
                            parsed["event"] == settings.DEFAULT_FALLBACK_STRING
                            or parsed["iso_start"] == settings.DEFAULT_FALLBACK_STRING
                        ):
                            db.finish_email(
                                user_email, email_id, "skipped", reason="no_actionable_event", subject=subject
                            )
                            skipped_count += 1
                            handled_message_ids.append(email_id)
                            continue

                        # Reject malformed dates instead of silently substituting a different day.
                        try:
                            normalized_start = normalize_iso_datetime(parsed["iso_start"])
                        except (ValueError, KeyError) as exc:
                            db.finish_email(
                                user_email,
                                email_id,
                                "skipped",
                                reason="invalid_extracted_date",
                                error=str(exc)[:1000],
                                subject=subject,
                            )
                            skipped_count += 1
                            handled_message_ids.append(email_id)
                            continue

                        if normalized_start < datetime.datetime.now(ZoneInfo(settings.TIMEZONE)):
                            db.finish_email(
                                user_email,
                                email_id,
                                "skipped",
                                reason="event_date_in_past",
                                event_title=parsed["event"],
                                event_start=normalized_start.isoformat(),
                                subject=subject,
                            )
                            skipped_count += 1
                            print(f"Skipped past event '{parsed['event']}' from '{subject}'")
                            handled_message_ids.append(email_id)
                            continue

                        event_id = calendar.inject_event(
                            summary=parsed["event"],
                            iso_start_str=normalized_start.isoformat(),
                            venue=parsed["venue"],
                            idempotency_key=f"{user_email}:{email_id}",
                        )
                        if not event_id:
                            db.finish_email(
                                user_email,
                                email_id,
                                "failed",
                                reason="calendar_insert_failed",
                                subject=subject,
                            )
                            failed_count += 1
                            continue

                        db.finish_email(
                            user_email,
                            email_id,
                            "processed",
                            event_id=event_id,
                            event_title=parsed["event"],
                            event_start=parsed["iso_start"],
                            subject=subject,
                        )
                        processed_count += 1
                        handled_message_ids.append(email_id)
                        print(f"### Calendar Synchronization Successful. Event Track Record ID: {event_id}")
                    except Exception as exc:
                        db.finish_email(
                            user_email,
                            email_id,
                            "failed",
                            reason="processing_exception",
                            error=str(exc)[:1000],
                            subject=subject,
                        )
                        failed_count += 1
                        cycle_error = str(exc)[:1000]
                        print(f"Processing failed for '{subject}' ({user_email}): {exc}")

                if handled_message_ids:
                    try:
                        gmail.mark_as_read_many(handled_message_ids)
                    except Exception as exc:
                        # MongoDB terminal states prevent duplicate event creation;
                        # a later poll can retry this one batched Gmail update.
                        print(f"Could not mark {len(handled_message_ids)} handled email(s) as read: {exc}")

                db.update_worker_status(
                    status="running",
                    model=settings.LLM_MODEL_NAME,
                    active_users=len(active_users),
                    processed_count=processed_count,
                    skipped_count=skipped_count,
                    failed_count=failed_count,
                )
                # Both Google clients share credentials, so persist refreshed access tokens.
                db.update_user_token_info(user_email, json.loads(credentials.to_json()))

            db.update_worker_status(
                status="running",
                model=settings.LLM_MODEL_NAME,
                last_cycle_at=time.time(),
                active_users=len(active_users),
                processed_count=processed_count,
                skipped_count=skipped_count,
                failed_count=failed_count,
                last_error=cycle_error,
            )
        except Exception as exc:
            print(f"Worker cycle failed: {exc}")
            try:
                db.update_worker_status(
                    status="error",
                    model=settings.LLM_MODEL_NAME,
                    last_cycle_at=time.time(),
                    last_error=str(exc)[:1000],
                )
            except Exception as status_exc:
                print(f"Could not persist worker error status: {status_exc}")

        elapsed = int(time.time() - cycle_started)
        sleep_for = max(0, settings.POLLING_INTERVAL_SECONDS - elapsed)
        print(
            f"\n ----- Polling cycle complete. Created: {processed_count}; "
            f"skipped: {skipped_count}; failed: {failed_count}. "
            f"Sleeping for {sleep_for} seconds..."
        )
        time.sleep(sleep_for)


if __name__ == "__main__":
    run_worker_loop()
