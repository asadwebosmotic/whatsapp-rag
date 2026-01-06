
import os
from langchain_google_genai import ChatGoogleGenerativeAI
from dotenv import load_dotenv
from config import settings

load_dotenv('.env')


def get_llm():
    """
    Initialize and return the Google Gemini LLM instance
    """
    google_api_key = settings.GEMINI_API_KEY
    if not google_api_key:
        raise ValueError("GOOGLE_API_KEY environment variable is required")
    
    llm = ChatGoogleGenerativeAI(
        model=settings.GEMINI_MODEL,
        google_api_key=google_api_key
    )
    return llm
