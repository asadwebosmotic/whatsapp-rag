"""
Configuration settings for the hospital WhatsApp bot.
Loads all environment variables and provides default values.
"""
import os
from dotenv import load_dotenv

load_dotenv()

class Settings:
    # WhatsApp Configuration
    GRAPH_API_BASE: str = os.getenv('GRAPH_API_BASE')
    PHONE_NUMBER_ID: str = os.getenv('PHONE_NUMBER_ID')
    ACCESS_TOKEN: str = os.getenv('ACCESS_TOKEN')
    VERIFY_TOKEN: str = os.getenv('VERIFY_TOKEN')
    
    # WhatsApp Cloud API Configuration
    BUSINESS_ACCOUNT_ID: str = os.getenv('BUSINESS_ACCOUNT_ID')
    WEBHOOK: str = os.getenv('WEBHOOK')

    # MongoDB Configuration
    MONGO_URI: str = os.getenv('MONGO_URI')
    MONGO_DB_NAME: str = os.getenv('DATABASE_NAME')
    
    # Gemini API Configuration
    GEMINI_API_KEY: str = os.getenv('GEMINI_API_KEY')
    GEMINI_MODEL: str = os.getenv('GEMINI_MODEL')
    LLAMAPARSE_API_KEY: str = os.getenv('LLAMAPARSE_API_KEY')
    
    # Google Calendar & Gmail Configuration
    GOOGLE_SERVICE_ACCOUNT_FILE: str = os.getenv('GOOGLE_SERVICE_ACCOUNT_FILE')
    HOSPITAL_EMAIL: str = os.getenv('HOSPITAL_EMAIL')
    EMAIL_PASSWORD: str = os.getenv('EMAIL_PASSWORD')
    
    # Qdrant Configuration
    QDRANT_HOST: str = os.getenv('QDRANT_HOST', 'localhost')
    QDRANT_PORT: int = int(os.getenv('QDRANT_PORT', '6333'))
    QDRANT_COLLECTION: str = os.getenv('QDRANT_COLLECTION', 'whatsapp_bot')
    
    # Application Settings
    DEBUG: bool = os.getenv('DEBUG', 'False').lower() == 'true'
    LOG_LEVEL: str = os.getenv('LOG_LEVEL', 'INFO')

settings = Settings()
