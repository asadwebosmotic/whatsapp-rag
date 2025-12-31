
import os
import sys
from google import genai
from dotenv import load_dotenv

# Add project root to path
sys.path.append(os.getcwd())

# Import tool declarations
from tools.availability_tool import AVAILABILITY_FUNCTION_DECLARATION
from tools.booking_tool import BOOKING_FUNCTION_DECLARATION
from tools.email_tool import EMAIL_FUNCTION_DECLARATION
from tools.rag_tool import RAG_FUNCTION_DECLARATION

try:
    print("Attempting to create Tool object...")
    
    tools = [
        genai.types.Tool(
            function_declarations=[
                genai.types.FunctionDeclaration(**AVAILABILITY_FUNCTION_DECLARATION),
                genai.types.FunctionDeclaration(**BOOKING_FUNCTION_DECLARATION),
                genai.types.FunctionDeclaration(**EMAIL_FUNCTION_DECLARATION),
                genai.types.FunctionDeclaration(**RAG_FUNCTION_DECLARATION)
            ]
        )
    ]
    
    print("Successfully created Tool object!")
    print(tools)

    # Also try to create the client and config to be sure
    load_dotenv()
    api_key = os.getenv('GEMINI_API_KEY')
    if not api_key:
        print("Skipping client creation (no API key)")
    else:
        client = genai.Client(api_key=api_key)
        config = {
            "system_instruction": "Test",
            "tools": tools,
            "temperature": 0.6
        }
        # We can't easily validate config without making a call, but this is a good start
        print("Config created successfully")

except Exception as e:
    print(f"\nERROR: {e}")
    import traceback
    traceback.print_exc()
