import os


class Config:
    """Application configuration loaded from environment variables."""

    APP_NAME = os.environ.get("APP_NAME", "CloudNotes")
    APP_VERSION = os.environ.get("APP_VERSION", "1.0.0")
    APP_ENV = os.environ.get("APP_ENV", "development")
    DEPLOYMENT_COLOR = os.environ.get("DEPLOYMENT_COLOR", "blue")
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-change-in-production")
    DATABASE_URL = os.environ.get(
        "DATABASE_URL",
        f"sqlite:///{os.path.abspath(os.environ.get('SQLITE_PATH', 'notes_app.db'))}"
    )
    LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO")
    TOKEN_TTL_SECONDS = int(os.environ.get("TOKEN_TTL_SECONDS", "86400"))
