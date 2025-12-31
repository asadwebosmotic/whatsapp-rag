"""
Chat utility with Gemini 2.5 Flash function calling orchestration.
This module handles all LLM interactions and tool orchestration for the WhatsApp bot.
"""
import os
import json
import logging
from typing import List, Dict, Any, Optional
from dotenv import load_dotenv
from google import genai
from google.genai.errors import ClientError
from config import settings

from src.whatsapp_client import (
    fetch_messages_by_number, 
    send_template_message, 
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
    # Use default version
    client = genai.Client(api_key=GEMINI_API_KEY)

# Pass functions directly - SDK handles schema generation
AVAILABLE_TOOLS = [
    check_doctor_availability,
    book_appointment,
    send_appointment_emails,
    search_hospital_documents
]

# Tool function mapping
TOOL_FUNCTIONS = {
    "check_doctor_availability": check_doctor_availability,
    "book_appointment": book_appointment,
    "send_appointment_emails": send_appointment_emails,
    "search_hospital_documents": search_hospital_documents
}

def format_conversation_history(messages: List[Dict[str, Any]]) -> List[Dict[str, str]]:
    """
    Format conversation history from MongoDB messages into Gemini chat format.
    
    Args:
        messages: List of message dictionaries from MongoDB
    
    Returns:
        List of chat messages in Gemini format
    """
    if not messages:
        return []
    
    chat_history = []
    for msg in messages:
        msg_type = msg.get('type', '')
        body = msg.get('body', '')
        from_number = msg.get('from', '')
        to_number = msg.get('to', '')
        
        # User messages
        if from_number and body and msg_type in ['text', 'button', 'interactive']:
            chat_history.append({
                "role": "user",
                "parts": [body]
            })
        # Bot messages
        elif to_number and body:
            chat_history.append({
                "role": "model",
                "parts": [body]
            })
    
    return chat_history

def execute_function_call(function_name: str, function_args: Dict[str, Any]) -> Any:
    """
    Execute a tool function based on Gemini's function call.
    
    Args:
        function_name: Name of the function to call
        function_args: Arguments to pass to the function
    
    Returns:
        Result of the function execution
    """
    try:
        logger.info(f"Executing function: {function_name} with args: {json.dumps(function_args, indent=2)}")
        
        if function_name not in TOOL_FUNCTIONS:
            logger.error(f"Unknown function: {function_name}")
            return {"error": f"Unknown function: {function_name}"}
        
        function_to_call = TOOL_FUNCTIONS[function_name]
        result = function_to_call(**function_args)
        
        logger.info(f"Function {function_name} result: {json.dumps(result, indent=2)}")
        return result
    
    except Exception as e:
        logger.error(f"Error executing function {function_name}: {e}")
        return {"error": str(e)}

def generate_response(user_message: str, phone_number: str) -> str:
    """
    Generate a response using Gemini with function calling.
    The LLM will orchestrate which tools to call based on the user's query.
    
    Args:
        user_message: The current user message
        phone_number: User's phone number for fetching conversation history
    
    Returns:
        str: The final response to send to the user
    """
    try:
        # Fetch conversation history (handle MongoDB errors gracefully)
        try:
            history_messages = fetch_messages_by_number(phone_number, 0)
            chat_history = format_conversation_history(history_messages)
            logger.info(f"Loaded {len(chat_history)} messages from conversation history")
        except Exception as db_error:
            logger.warning(f"Could not fetch conversation history (MongoDB may be down): {db_error}")
            logger.info("Proceeding with empty conversation history")
            chat_history = []
        
        # System instruction for the hospital assistant
        system_instruction = """You are a helpful hospital customer care assistant communicating via WhatsApp. Your role is to:

        1. **Check Doctor Availability**: When users ask about doctor availability, use the check_doctor_availability tool.
        2. **Book Appointments**: When users want to book an appointment, first check availability, then use book_appointment tool.
        3. **Send Confirmations**: After booking, automatically send confirmation emails using send_appointment_emails tool.
        4. **Answer Hospital Questions**: For questions about hospital policies, visiting hours, facilities, etc., use the search_hospital_documents tool.

        **Important Guidelines:**
        - Be friendly, professional, and concise in your responses
        - Always confirm details before booking appointments
        - Extract patient information (name, email, phone) naturally from the conversation
        - When booking, ask for missing information if needed (name, email)
        - The user's phone number is available from their WhatsApp
        - Use proper date formats (YYYY-MM-DD) and time formats (HH:MM)
        - After successfully booking, thank the user and provide all appointment details
        - If no relevant documents are found in RAG, politely say you don't have that information

        **Tool Usage:**
        - Use check_doctor_availability when asked "Is Dr. X available on Y at Z time?"
        - Use book_appointment only after availability is confirmed and you have all required details
        - Use send_appointment_emails immediately after booking
        - Use search_hospital_documents for general hospital information queries

        Keep responses concise and suitable for WhatsApp (avoid very long messages)."""

        # Check if client is available
        if not client:
            logger.error("Gemini client not initialized. Check GEMINI_API_KEY.")
            return "Sorry, the AI service is currently unavailable. Please try again later."

        # Build chat contents with history + current message
        contents = []
        
        # Add conversation history
        for msg in chat_history:
            # Create Part objects from strings
            parts = [genai.types.Part(text=p) for p in msg["parts"]]
            contents.append(genai.types.Content(
                role=msg["role"],
                parts=parts
            ))
        
        # Add current user message
        contents.append(genai.types.Content(
            role="user",
            parts=[genai.types.Part(text=user_message)]
        ))
        
        logger.info(f"Sending to Gemini with {len(contents)} messages in conversation")
        
        print(f"DEBUG: calling generate_content with model='gemini-2.5-flash' and automatic tools")

        # Fallback mechanism for tools
        response = None
        try:
            # Generate response with tools
            response = client.models.generate_content(
                model=settings.GEMINI_MODEL,
                contents=contents,
                config={
                    "system_instruction": system_instruction,
                    # Pass functions directly!
                    "tools": AVAILABLE_TOOLS,
                    "temperature": 0.6
                }
            )
            logger.info(f"Initial Gemini response received with tools")
        except Exception as e:
            # Catch ANY error during tool generation (ClientError or other)
            error_msg = str(e)
            logger.warning(f"Failed to use tools: {error_msg}. Falling back to text-only mode.")
            print(f"DEBUG: Falling back to text-only mode due to error: {error_msg}")
            
            # Remove specific tool instructions from system prompt to avoid confusing the model
            fallback_system_instruction = system_instruction + "\n\nNOTE: You strictly CANNOT use tools right now due to a system error. Answer general questions only and apologize if you cannot perform actions like booking."
            print("DEBUG: Attempting fallback with fresh client and models/gemini-2.5-flash")
            fallback_client = genai.Client(api_key=settings.GEMINI_API_KEY)
            response = fallback_client.models.generate_content(
                model=settings.GEMINI_MODEL,
                contents=user_message
            )
            logger.info(f"Fallback Gemini response received (no tools)")

        
        # Handle function calling loop (only if response has tools)
        max_iterations = 10
        iteration = 0
        
        while iteration < max_iterations:
            iteration += 1
            
            # Check if there are function calls
            function_calls = []
            if response.candidates and len(response.candidates) > 0:
                for part in response.candidates[0].content.parts:
                    if part.function_call:
                        function_calls.append(part.function_call)
            
            if not function_calls:
                # No more function calls, extract text response
                logger.info(f"No function calls in iteration {iteration}, extracting final response")
                break
            
            logger.info(f"Iteration {iteration}: Processing {len(function_calls)} function call(s)")
            
            # Execute all function calls and build function responses
            function_results = []
            for func_call in function_calls:
                function_name = func_call.name
                function_args = dict(func_call.args) if func_call.args else {}
                
                # Execute the function
                result = execute_function_call(function_name, function_args)
                
                # Add function result to contents
                function_results.append({
                    "function_call": func_call, # Save the original FunctionCall object
                    "function_response": genai.types.FunctionResponse(
                        name=function_name,
                        response=result
                    )
                })
            
            # Build new contents with function results
            # Add assistant's function call
            parts_model = [genai.types.Part(function_call=fr["function_call"]) for fr in function_results]
            contents.append(genai.types.Content(
                role="model",
                parts=parts_model
            ))
            
            # Add function responses
            parts_user = [genai.types.Part(function_response=fr["function_response"]) for fr in function_results]
            contents.append(genai.types.Content(
                role="user",
                parts=parts_user
            ))
            
            logger.info(f"Sending {len(function_results)} function response(s) back to Gemini")
            
            # Get next response from Gemini
            response = client.models.generate_content(
                model=settings.GEMINI_MODEL,
                contents=contents,
                config={
                    "system_instruction": system_instruction,
                    "tools": AVAILABLE_TOOLS,
                    "temperature": 0.6
                }
            )
        
        # Extract final text response
        final_response = ""
        if response.candidates and len(response.candidates) > 0:
            for part in response.candidates[0].content.parts:
                if hasattr(part, 'text') and part.text:
                    final_response += part.text
        
        if not final_response:
            final_response = "I apologize, but I'm having trouble processing your request. Please try again."
        
        logger.info(f"Final response: {final_response[:200]}...")
        return final_response.strip()
    
    except Exception as e:
        import traceback
        with open("error_log.txt", "w") as f:
            f.write(f"Error in generate_response: {str(e)}\n\n")
            f.write(traceback.format_exc())
        logger.error(f"Error in generate_response: {e}", exc_info=True)
        return "I apologize, but I'm having trouble processing your message right now. Please try again later."
    
def auto_respond_to_message(from_number: str, message_body: str) -> None:
    """
    Automatically generate and send a response to an incoming message using Gemini AI.
    
    Logic:
    - Always use Gemini LLM with function calling for intelligent responses
    - Fetches conversation history if MongoDB is available
    - If MongoDB is unavailable, proceeds with empty history
    
    Args:
        from_number: User's phone number
        message_body: The message text
    """
    try:
        logger.info(f"auto_respond start from={from_number} message={message_body}")

        # Always generate AI response with function calling
        # MongoDB history is fetched inside generate_response (handles errors gracefully)
        logger.info(f"generating gemini response with tools for from={from_number}")
        llm_response = generate_response(message_body, from_number)
        send_text_message(from_number, llm_response)

    except WhatsAppAPIError as e:
        logger.error(f"auto_respond whatsapp error from={from_number} error={str(e)}")
    except Exception as e:
        import traceback
        with open("error_log.txt", "w") as f:
            f.write(f"Error in auto_respond: {str(e)}\n\n")
            f.write(traceback.format_exc())
        logger.error(f"auto_respond general error from={from_number} error={str(e)}", exc_info=True)
