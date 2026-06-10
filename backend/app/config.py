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

    # Dedicated least-privilege-by-convention service account for the chat AI
    # agent (admin role so it can read every branch, but a separate identity so
    # its secret rotates independently of the human admin login and its audit
    # trail is distinguishable).
    agent_email: str = "agent@cfcpharmacy.local"
    agent_password: str = "agent123"

    model_config = SettingsConfigDict(env_file=".env", case_sensitive=False)


settings = Settings()
