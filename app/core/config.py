from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    DATABASE_URL: str
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    COOKIE_SECURE: bool = False

    # ------------------------------------------------------- credit scoring
    CREDIT_INITIAL_SCORE: int = 500
    CREDIT_ON_TIME_INSTALLMENT_PAID: int = 10
    CREDIT_LOAN_COMPLETED_NO_OVERDUE: int = 30
    CREDIT_INSTALLMENT_OVERDUE: int = -20
    CREDIT_LOAN_DEFAULTED: int = -100
    CREDIT_LATE_PAYMENT_APPROVED: int = -5
    NEW_LOAN_REJECTION_ENABLED: bool = False
    NEW_LOAN_MAX_RISK_LEVEL: str = "VERY_HIGH"

    # ------------------------------------------------------------- penalties
    DEFAULT_AFTER_DAYS: int = 90
    PENALTY_FIRST: bool = True

    # -------------------------------------------------------------- scheduler
    SCHEDULER_ENABLED: bool = False
    SCHEDULER_HOUR: int = 1

    # ------------------------------ email (required, no defaults)
    SMTP_HOST: str
    SMTP_PORT: int
    SMTP_TLS: bool
    SMTP_USER: str
    SMTP_PASSWORD: str
    FROM_EMAIL: str
    FROM_NAME: str

    class Config:
        env_file = ".env"


settings = Settings()
