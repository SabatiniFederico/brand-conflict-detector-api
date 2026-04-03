from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env.local",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Core
    env: str = "local"

    # Database
    database_url: str
    test_database_url: str = ""

    # Image storage
    image_storage: str = "local"  # local | r2
    image_local_dir: str = "../brand-conflict-detector/data/figurative"
    r2_bucket: str = ""
    r2_account_id: str = ""
    r2_access_key: str = ""
    r2_secret_key: str = ""

    # Google OAuth
    google_client_id: str = ""
    google_client_secret: str = ""

    # JWT
    jwt_secret_key: str = "change-me"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30

    # Whitelist
    allowed_emails: str = ""  # comma-separated; empty = no whitelist enforced

    # Stripe
    stripe_secret_key: str = ""
    stripe_webhook_secret: str = ""

    # Workers
    inpi_sync_enabled: bool = False

    # Seed data paths (local only)
    brand_data_dir: str = "../brand-conflict-detector/data/denominative"
    idf_data_dir: str = "../brand-conflict-detector/data/idf"

    @property
    def is_production(self) -> bool:
        return self.env == "production"

    @property
    def allowed_email_list(self) -> list[str]:
        if not self.allowed_emails:
            return []
        return [e.strip().lower() for e in self.allowed_emails.split(",") if e.strip()]


settings = Settings()
