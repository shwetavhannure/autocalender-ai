import os
from dotenv import load_dotenv

# Automatically look up and load the environment configurations
load_dotenv()

class Settings:
    # Infrastructure Core Configuration
    HOST: str = os.getenv("HOST", "127.0.0.1")
    PORT: int = int(os.getenv("PORT", "8000"))
    
    # Large Language Model Pipeline Options (Google Gemini API)
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
    LLM_MODEL_NAME: str = os.getenv("LLM_MODEL_NAME", "gemini-3.8-flash")

    # Cloud Database Persistence
    MONGO_URI: str = os.getenv("MONGO_URI", "")
    TOKEN_ENCRYPTION_KEY: str = os.getenv("TOKEN_ENCRYPTION_KEY", "")
    
    # Cryptographic Session Security
    SESSION_SECRET_KEY: str = os.getenv("SESSION_SECRET_KEY", "fallback_default_secure_string_do_not_use_in_prod")
    
    # Internal File System Directories
    BASE_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    CREDENTIALS_PATH: str = os.path.join(BASE_DIR, "config", "credentials.json")
    
    # Multi-User Google Workspace Integration Scopes
    GOOGLE_SCOPES: list = [
        'https://www.googleapis.com/auth/gmail.modify',
        'https://www.googleapis.com/auth/calendar',
        'https://www.googleapis.com/auth/userinfo.email'
    ]
    
    # Background Scheduling Loops & Regional Clocks
    TIMEZONE: str = os.getenv("TIMEZONE", "Asia/Kolkata")
    POLLING_INTERVAL_SECONDS: int = int(os.getenv("POLLING_INTERVAL_SECONDS", "300"))
    MAX_EMAILS_PER_POLL: int = int(os.getenv("MAX_EMAILS_PER_POLL", "5"))
    WORKER_HEARTBEAT_TIMEOUT_SECONDS: int = int(
        os.getenv("WORKER_HEARTBEAT_TIMEOUT_SECONDS", str(max(POLLING_INTERVAL_SECONDS * 2, 120)))
    )

    # Configurable Administrative Constraints
    DEFAULT_FALLBACK_STRING: str = os.getenv("DEFAULT_FALLBACK_STRING", "Unknown")
    DEFAULT_FALLBACK_DAYS_AHEAD: int = int(os.getenv("DEFAULT_FALLBACK_DAYS_AHEAD", "1"))
    DEFAULT_FALLBACK_HOUR: int = int(os.getenv("DEFAULT_FALLBACK_HOUR", "9"))
    DEFAULT_FALLBACK_MINUTE: int = int(os.getenv("DEFAULT_FALLBACK_MINUTE", "0"))
    DEFAULT_FALLBACK_SECOND: int = int(os.getenv("DEFAULT_FALLBACK_SECOND", "0"))

# Expose a singleton configuration controller to guarantee structural consistency
settings = Settings()
