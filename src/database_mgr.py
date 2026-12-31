import datetime
import json

from cryptography.fernet import Fernet, InvalidToken
from pymongo import MongoClient
from pymongo.errors import ConnectionFailure, DuplicateKeyError

from config.settings import settings


def utc_now():
    return datetime.datetime.now(datetime.timezone.utc)


class DatabaseManager:
    def __init__(self):
        if not settings.MONGO_URI:
            raise ValueError("MONGO_URI is not configured.")
        if not settings.TOKEN_ENCRYPTION_KEY:
            raise ValueError("TOKEN_ENCRYPTION_KEY is not configured; generate a Fernet key and add it to .env.")

        try:
            self.client = MongoClient(settings.MONGO_URI, serverSelectionTimeoutMS=10000)
            self.client.admin.command("ping")
        except ConnectionFailure as exc:
            raise ConnectionFailure(f"MongoDB connection failed: {exc}") from exc
        print("MongoDB connection established.")

        try:
            self.cipher = Fernet(settings.TOKEN_ENCRYPTION_KEY.encode("ascii"))
        except (ValueError, UnicodeEncodeError) as exc:
            raise ValueError("TOKEN_ENCRYPTION_KEY must be a valid Fernet key.") from exc

        self.db = self.client.get_database("deadline_tracker")
        self.users_col = self.db["users"]
        self.processed_emails_col = self.db["processed_emails"]
        self.worker_status_col = self.db["worker_status"]
        self._initialize_indexes()

    def _initialize_indexes(self):
        self.users_col.create_index("email", unique=True)
        self.processed_emails_col.create_index(
            [("user_email", 1), ("email_id", 1)], unique=True
        )

    def _encrypt_token_info(self, token_info: dict) -> str:
        raw = json.dumps(token_info, separators=(",", ":")).encode("utf-8")
        return self.cipher.encrypt(raw).decode("ascii")

    def _decode_user(self, user: dict) -> dict:
        encrypted = user.get("token_info_encrypted")
        if encrypted:
            try:
                token_info = json.loads(self.cipher.decrypt(encrypted.encode("ascii")))
            except (InvalidToken, ValueError, UnicodeEncodeError) as exc:
                raise ValueError(f"Could not decrypt OAuth credentials for {user.get('email', 'account')}.") from exc
        else:
            # Migrate records written by earlier versions on first read.
            token_info = user.get("token_info")
            if not token_info:
                raise ValueError(f"OAuth credentials are missing for {user.get('email', 'account')}.")
            self.users_col.update_one(
                {"email": user["email"]},
                {
                    "$set": {"token_info_encrypted": self._encrypt_token_info(token_info)},
                    "$unset": {"token_info": ""},
                },
            )
        return {"email": user["email"], "token_info": token_info}

    def upsert_user(self, email: str, token_info: dict):
        now = utc_now()
        self.users_col.update_one(
            {"email": email},
            {
                "$set": {
                    "email": email,
                    "token_info_encrypted": self._encrypt_token_info(token_info),
                    "active": 1,
                    "updated_at": now,
                },
                "$setOnInsert": {"created_at": now},
                "$unset": {"token_info": ""},
            },
            upsert=True,
        )

    def update_user_token_info(self, email: str, token_info: dict):
        self.users_col.update_one(
            {"email": email},
            {
                "$set": {
                    "token_info_encrypted": self._encrypt_token_info(token_info),
                    "updated_at": utc_now(),
                },
                "$unset": {"token_info": ""},
            },
        )

    def get_all_active_users(self) -> list:
        users = self.users_col.find(
            {"active": 1},
            {"_id": 0, "email": 1, "token_info": 1, "token_info_encrypted": 1},
        )
        decoded = []
        for user in users:
            try:
                decoded.append(self._decode_user(user))
            except ValueError as exc:
                print(f"Skipping account with unreadable OAuth credentials: {exc}")
        return decoded

    def claim_email(self, user_email: str, email_id: str, stale_after_seconds: int = 900) -> bool:
        """Atomically claim a message, reclaiming failed or abandoned work."""
        now = utc_now()
        stale_before = now - datetime.timedelta(seconds=stale_after_seconds)
        query = {
            "user_email": user_email,
            "email_id": email_id,
            "processed_at": {"$exists": False},
            "$or": [
                {"status": {"$exists": False}},
                {"status": "failed"},
                {"status": "processing", "processing_started_at": {"$lt": stale_before}},
            ],
        }
        try:
            result = self.processed_emails_col.update_one(
                query,
                {
                    "$set": {
                        "status": "processing",
                        "processing_started_at": now,
                        "updated_at": now,
                    },
                    "$setOnInsert": {"user_email": user_email, "email_id": email_id},
                },
                upsert=True,
            )
            return result.upserted_id is not None or result.modified_count == 1
        except DuplicateKeyError:
            # Already completed or actively claimed by another worker.
            return False

    def finish_email(self, user_email: str, email_id: str, status: str, **fields):
        if status not in {"processed", "skipped", "failed"}:
            raise ValueError(f"Unsupported email processing status: {status}")
        now = utc_now()
        values = {"status": status, "updated_at": now, **fields}
        if status in {"processed", "skipped"}:
            values["processed_at"] = now
        else:
            values["failed_at"] = now
        self.processed_emails_col.update_one(
            {"user_email": user_email, "email_id": email_id},
            {"$set": values},
            upsert=True,
        )

    def get_email_record(self, user_email: str, email_id: str) -> dict | None:
        return self.processed_emails_col.find_one(
            {"user_email": user_email, "email_id": email_id}, {"_id": 0}
        )

    def update_worker_status(self, **fields):
        self.worker_status_col.update_one(
            {"_id": "main"},
            {"$set": {**fields, "heartbeat_at": utc_now()}},
            upsert=True,
        )

    def get_worker_status(self) -> dict | None:
        return self.worker_status_col.find_one({"_id": "main"}, {"_id": 0})

    def count_active_users(self) -> int:
        return self.users_col.count_documents({"active": 1})
