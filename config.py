import os
from dotenv import load_dotenv

load_dotenv()

class Settings:
    DATABASE_URL = os.getenv("DATABASE_URL", "")
    PEXELS_API_KEY = os.getenv("PEXELS_API_KEY", "")
    SECRET_KEY = os.getenv("SECRET_KEY","")
    ALGORITHM = os.getenv("ALGORITHM", "HS256")
    ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "1440"))
    CRON_API_KEY = os.getenv("CRON_API_KEY", "")
    RESEND_API_KEY = os.getenv("RESEND_API_KEY", "")
    RESEND_FROM_EMAIL = os.getenv("RESEND_FROM_EMAIL", "Re-Card <noreply@re-card.app>")
    
    if not DATABASE_URL or not SECRET_KEY or not ALGORITHM:
        raise ValueError("environment variables are required!")
        
settings = Settings()
