"""
Chat utility with Gemini 2.5 Flash function calling orchestration.
This module handles all LLM interactions and tool orchestration for the WhatsApp bot.
"""
import os
import json
import logging
import sys
from typing import List, Dict, Any, Optional

# Ensure UTF-8 encoding for stdout/stderr on Windows to handle emojis correctly
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

from dotenv import load_dotenv
from google import genai
from config import settings

from src.whatsapp_client import (
    fetch_messages_by_number, 
    send_text_message, 
    WhatsAppAPIError
)

# Import all tools - functions only
from tools.availability_tool import check_doctor_availability
from tools.booking_tool import book_appointment
from tools.email_tool import send_appointment_emails
from tools.rag_tool import search_hospital_documents

load_dotenv('.env')
logger = logging.getLogger(__name__)

# Configure Gemini
GEMINI_API_KEY = settings.GEMINI_API_KEY
if not GEMINI_API_KEY:
    logger.error("GEMINI_API_KEY not found in environment variables")
    client = None
else:
    client = genai.Client(api_key=GEMINI_API_KEY)

# Pass functions directly - SDK handles schema generation
AVAILABLE_TOOLS = [
    check_doctor_availability,
    book_appointment,
    search_hospital_documents,
    send_appointment_emails
]

# Tool function mapping
TOOL_FUNCTIONS = {
    "check_doctor_availability": check_doctor_availability,
    "book_appointment": book_appointment,
    "search_hospital_documents": search_hospital_documents,
    "send_appointment_emails": send_appointment_emails
}

def format_conversation_history(messages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Format conversation history from MongoDB messages into Gemini chat format.
    """
    if not messages:
        return []
    
    chat_history = []
    bot_number = settings.PHONE_NUMBER_ID
    
    for msg in messages:
        body = msg.get('body', '')
        if not body:
            continue
            
        from_number = msg.get('from', '')
        
        # If from bot, it's model. Otherwise, user.
        if str(from_number) == str(bot_number):
            chat_history.append({
                "role": "model",
                "parts": [{"text": body}]
            })
        else:
            chat_history.append({
                "role": "user",
                "parts": [{"text": body}]
            })
    
    return chat_history

def execute_function_call(function_name: str, function_args: Dict[str, Any]) -> Any:
    """Execute a tool function based on Gemini's function call."""
    try:
        logger.info(f"Executing function: {function_name}")
        
        if function_name not in TOOL_FUNCTIONS:
            logger.error(f"Unknown function: {function_name}")
            return {"error": f"Unknown function: {function_name}"}
        
        function_to_call = TOOL_FUNCTIONS[function_name]
        result = function_to_call(**function_args)
        
        # Log limited result
        res_str = json.dumps(result, default=str)
        logger.info(f"Function {function_name} result: {res_str[:200]}...")
        return result
    
    except Exception as e:
        logger.error(f"Error executing function {function_name}: {e}")
        return {"error": str(e)}

# Fallback memory
FALLBACK_CHAT_HISTORY: Dict[str, List[Dict[str, Any]]] = {}

def generate_response(user_message: str, phone_number: str) -> str:
    """Generate a response using Gemini with function calling."""
    try:
        # 1. Fetch history
        chat_history = []
        try:
            history_messages = fetch_messages_by_number(phone_number, 10)
            history_messages.reverse()
            chat_history = format_conversation_history(history_messages)
            logger.info(f"Loaded {len(chat_history)} messages from history")
        except Exception as db_error:
            logger.warning(f"DB Error: {db_error}")
            chat_history = FALLBACK_CHAT_HISTORY.get(phone_number, [])

        # 2. System Instruction
        system_instruction = f"""You are 'Hospital Assistant Pro'. You represent the hospital directly.
        
        **CORE AGENT RULES:**
        1. **Agency**: You have REAL tools. Use them. Never say you are an AI.
        2. **Chit-chat & Greetings**: Respond naturally to greetings. DO NOT call tools for simple "Hi/Hello".
        3. **Doctors**: We have: Dr. Sarah Johnson (Cardiology), Dr. Michael Chen (Orthopedics), Dr. Priya Sharma (Pediatrics), and Dr. Amit Shah (Physician).
        4. **Bookings**: ALWAYS call `check_doctor_availability` before `book_appointment`. 
           The `book_appointment` tool automatically sends confirmation emails to BOTH the patient and the doctor, so you do NOT need to call `send_appointment_emails` separately after booking.
        5. **Identification**: User Phone: {phone_number}.
        
        **MANDATORY RESPONSE RULE:**
        After executing any tools, you MUST respond with a clear, friendly confirmation message. Never finish without providing a text response.
        
        **RESPONSE STYLE:** Professional, brief, and helpful."""

        if not client:
            return "Sorry, the AI service is currently unavailable."

        # 3. Build contents
        contents = []
        # Convert simple chat_history into proper Content objects
        for msg in chat_history:
            contents.append(genai.types.Content(
                role=msg["role"],
                parts=[genai.types.Part(text=p["text"]) for p in msg["parts"] if "text" in p]
            ))
        
        contents.append(genai.types.Content(
            role="user",
            parts=[genai.types.Part(text=user_message)]
        ))

        # 4. Tool Execution Loop
        max_iterations = 10
        iteration = 0
        all_model_texts = []
        all_tool_outputs = []
        
        # First call
        response = client.models.generate_content(
            model=settings.GEMINI_MODEL,
            contents=contents,
            config={
                "system_instruction": system_instruction,
                "tools": AVAILABLE_TOOLS,
                "temperature": 0.6
            }
        )

        while iteration < max_iterations:
            iteration += 1
            function_calls = []
            
            if response.candidates and response.candidates[0].content:
                for part in response.candidates[0].content.parts:
                    if part.function_call:
                        function_calls.append(part.function_call)
                    elif hasattr(part, 'text') and part.text:
                        all_model_texts.append(part.text)
                        logger.info(f"Model generated text in turn {iteration}: {part.text[:50]}...")

            if not function_calls:
                break

            logger.info(f"Iteration {iteration}: Executing {len(function_calls)} tool(s)")
            function_responses = []
            for fc in function_calls:
                result = execute_function_call(fc.name, dict(fc.args) if fc.args else {})
                if isinstance(result, dict) and "message" in result:
                    all_tool_outputs.append(result["message"])
                
                function_responses.append({
                    "function_call": fc,
                    "function_response": genai.types.FunctionResponse(name=fc.name, response=result)
                })

            # Append turns to history
            contents.append(genai.types.Content(
                role="model",
                parts=[genai.types.Part(function_call=fr["function_call"]) for fr in function_responses]
            ))
            contents.append(genai.types.Content(
                role="user",
                parts=[genai.types.Part(function_response=fr["function_response"]) for fr in function_responses]
            ))

            # Fetch next turn
            response = client.models.generate_content(
                model=settings.GEMINI_MODEL,
                contents=contents,
                config={"system_instruction": system_instruction, "tools": AVAILABLE_TOOLS, "temperature": 0.6}
            )

        # 5. Final Response Selection (Rule of Thumb)
        combined_model_text = " ".join(all_model_texts).strip()
        last_candidate_text = ""
        if response.candidates and response.candidates[0].content:
            last_candidate_text = "".join([p.text for p in response.candidates[0].content.parts if hasattr(p, 'text') and p.text]).strip()

        final_response = ""
        if combined_model_text:
            final_response = combined_model_text
        elif last_candidate_text:
            final_response = last_candidate_text
        elif all_tool_outputs:
            confirms = [m for m in all_tool_outputs if "confirmed" in m.lower() or "✅" in m]
            final_response = confirms[-1] if confirms else all_tool_outputs[-1]
        else:
            final_response = "I have processed your request. Is there anything else I can help you with?"

        # 6. Update Fallback
        if phone_number not in FALLBACK_CHAT_HISTORY:
            FALLBACK_CHAT_HISTORY[phone_number] = []
        FALLBACK_CHAT_HISTORY[phone_number].append({"role": "user", "parts": [{"text": user_message}]})
        FALLBACK_CHAT_HISTORY[phone_number].append({"role": "model", "parts": [{"text": final_response}]})
        if len(FALLBACK_CHAT_HISTORY[phone_number]) > 20:
            FALLBACK_CHAT_HISTORY[phone_number] = FALLBACK_CHAT_HISTORY[phone_number][-20:]

        return final_response.strip()

    except Exception as e:
        logger.error(f"Critical error in generate_response: {e}", exc_info=True)
        return "I apologize, but I'm having trouble processing your message right now. Please try again later."

def auto_respond_to_message(from_number: str, message_body: str) -> None:
    """Auto-respond wrapper."""
    try:
        logger.info(f"Auto-response triggered for {from_number}")
        llm_response = generate_response(message_body, from_number)
        send_text_message(from_number, llm_response)
    except Exception as e:
        logger.error(f"Error in auto_respond: {e}")
