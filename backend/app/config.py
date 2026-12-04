from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    mongo_uri: str = "mongodb://root:rootpass@mongo:27017/pharmacy?authSource=admin"
    mongo_db: str = "pharmacy"

    jwt_secret: str = "change-me"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 720

    admin_email: str = "admin@cfcpharmacy.local"
    admin_password: str = "admin123"
    pharmacist_password: str = "pharma123"

    # Service account of the chat AI agent (SRS FR-049). It has the "agent" role:
    # it can call only the agent API (deps.require_agent), which shows every
    # branch. It cannot use the staff routes. A separate identity also lets its
    # secret rotate apart from the human admin login. The voice AI agent gets its
    # own "agent" account on the Users page (FR-071).
    agent_email: str = "agent@cfcpharmacy.local"
    agent_password: str = "agent123"

    # --- Phase 2: prescriptions & orders -----------------------------------
    # Fernet key for prescription-image encryption at rest. Generate with:
    #   python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
    # Empty → an ephemeral key is generated at boot (images unreadable after
    # restart) and a loud warning logged. Always set this in production.
    prescription_enc_key: str = ""
    # Encrypted prescription IMAGES are purged after this many days (TTL index);
    # the prescription record/metadata is retained for the audit trail.
    prescription_retention_days: int = 180
    # Quantity caps for chat-originated orders (anti-stockpiling compliance gate).
    order_max_lines: int = 5
    order_max_line_qty: int = 10
    reservation_hold_hours: int = 24

    model_config = SettingsConfigDict(env_file=".env", case_sensitive=False)


settings = Settings()
