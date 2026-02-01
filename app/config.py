"""Application configuration using Pydantic Settings."""
from pydantic import Field
from pydantic_settings import BaseSettings
from functools import lru_cache
from typing import Optional, Literal

class Settings(BaseSettings):
    """
    Application settings loaded from environment variables.
    
    Startup will FAIL if required variables are missing.
    """
    
    # Environment (Required)
    env: Literal["development", "staging", "production"] = "development"
    
    # Database (Required)
    # No default value allowed in production-ready app to force explicit configuration
    database_url: str
    
    # JWT (Required & Stable)
    # WARNING: Changing this invalidates all existing tokens
    jwt_secret_key: str
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 1440  # 24 hours
    
    # College Email Domain
    allowed_email_domain: str = "college.edu"

    # CORS
    cors_origins: list[str] = ["*"]

    
    # OTP
    otp_expire_minutes: int = 10
    otp_length: int = 6
    max_otp_requests: int = 20
    
    # Email/SMTP (Optional)
    smtp_host: Optional[str] = "smtp.gmail.com"
    smtp_port: int = 465  # CHANGE THIS: Default to 465
    smtp_user: Optional[str] = None
    smtp_password: Optional[str] = None

    email_from: str = "noreply@college.edu"

    # Admin
    admin_email: str = Field(
        default="okaticheppali@gmail.com",
        env="ADMIN_EMAIL"
    )
    
    @property
    def is_production(self) -> bool:
        return self.env == "production"
    
    class Config:
        env_file = ".env"
        extra = "ignore"
        case_sensitive = False

@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()
