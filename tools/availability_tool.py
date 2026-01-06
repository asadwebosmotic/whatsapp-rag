"""
Doctor Availability Checking Tool
Checks if a specific doctor is available on a given date and time.
"""
import json
import os
from datetime import datetime
from typing import Dict, Any, Optional
import logging

logger = logging.getLogger(__name__)

# Load doctors data
DOCTORS_FILE = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "doctors.json")

def load_doctors_data() -> Dict[str, Any]:
    """Load doctors data from JSON file"""
    try:
        with open(DOCTORS_FILE, 'r') as f:
            return json.load(f)
    except Exception as e:
        logger.error(f"Error loading doctors data: {e}")
        return {"doctors": []}

def check_doctor_availability(
    doctor_name: str,
    date: Optional[str] = None,  # Format: YYYY-MM-DD
    time: Optional[str] = None   # Format: HH:MM
) -> Dict[str, Any]:
    """
    Find doctors and check their availability. 
    Can search by Name (e.g. "Sarah"), Specialization (e.g. "Orthopedics"), or list all.
    
    Args:
        doctor_name: Search query - can be Doctor's Name, Specialization, or "all".
        date: Optional. Date in YYYY-MM-DD format.
        time: Optional. Time in HH:MM format.
    
    Returns:
        Dict with availability details or list of matching doctors.
    """
    try:
        doctors_data = load_doctors_data()
        docs_list = doctors_data.get("doctors", [])
        
        # 1. Handle "list all" case
        if doctor_name.lower() in ["all", "list", "anyone"]:
            matches = docs_list
        else:
            # 2. Search by Name OR Specialization
            matches = []
            query = doctor_name.lower()
            for doc in docs_list:
                # Check name
                if query in doc["name"].lower():
                    matches.append(doc)
                    continue # Avoid double adding
                # Check specialization
                if query in doc["specialization"].lower():
                    matches.append(doc)
        
        # Handle search results
        if not matches:
             # Try stricter fuzzy search or just return failed
            all_specs = set(d["specialization"] for d in docs_list)
            return {
                "available": False,
                "message": f"So sorry, I couldn't find any doctor matching '{doctor_name}'.\nWe have specialists in: {', '.join(all_specs)}.",
                "doctor": None
            }
            
        # If multiple matches (e.g. searched "Orthopedics" and found 1, or searched "all")
        # OR if we found matches but the user didn't ask for a specific date (just probing)
        if len(matches) > 1 or (len(matches) == 1 and not date and query in matches[0]["specialization"].lower() and query not in matches[0]["name"].lower()):
            # Return list of found doctors
            found_list = []
            for doc in matches:
                found_list.append(f"• {doc['name']} ({doc['specialization']})")
            
            msg = f"Here are the doctors I found matching '{doctor_name}':\n" + "\n".join(found_list)
            if len(matches) == 1:
                msg += "\n\nWould you like to see the schedule for this doctor?"
            else:
                msg += "\n\nPlease let me know which one you'd like to check."
                
            return {
                "available": True,
                "message": msg,
                "doctors_found": [d["name"] for d in matches]
            }

        # If exactly one match (likely a specific name search), proceed to Schedule Check
        doctor = matches[0]
        
        # From here, use existing logic for single doctor ...
        doc_info = {
            "id": doctor["id"],
            "name": doctor["name"],
            "specialization": doctor["specialization"],
            "email": doctor["email"],
            "consultation_duration": doctor["consultation_duration"]
        }

        # CASE 1: General Weekly Schedule (No date provided)
        if not date:
            availability = doctor.get("availability", {})
            schedule_lines = []
            for day, slots in availability.items():
                if slots:
                    formatted_slots = ", ".join(slots)
                    schedule_lines.append(f"- *{day.capitalize()}*: {formatted_slots}")
            
            schedule_str = "\n".join(schedule_lines)
            return {
                "available": True, 
                "message": f"🗓️ **{doctor['name']} ({doctor['specialization']}) General Schedule:**\n{schedule_str}\n\nPlease provide a specific date (YYYY-MM-DD) and time if you'd like to book.",
                "doctor": doc_info,
                "schedule": availability
            }

        # CASE 2 & 3: Date is provided
        try:
            date_obj = datetime.strptime(date, "%Y-%m-%d")
            day_name = date_obj.strftime("%A").lower()
        except ValueError:
            return {
                "available": False,
                "message": f"Invalid date format: {date}. Please use YYYY-MM-DD format.",
                "doctor": doc_info
            }

        availability = doctor.get("availability", {})
        day_slots = availability.get(day_name, [])

        if not day_slots:
            return {
                "available": False,
                "message": f"Dr. {doctor['name']} is not available on {day_name.capitalize()}s ({date}).",
                "doctor": doc_info,
                "is_work_day": False
            }

        # If only date provided (no time), return slots for that day
        if not time:
            return {
                "available": True,
                "message": f"✅ Dr. {doctor['name']} is available on {date} ({day_name.capitalize()}).\nAvailable Slots: {', '.join(day_slots)}\n\nPlease provide a specific time from these slots to book.",
                "doctor": doc_info,
                "slots": day_slots,
                "day": day_name
            }

        # CASE 3: Specific Time Check
        try:
            # Flexible time parsing
            try:
                # Try 24-hour format first (14:00)
                requested_time_obj = datetime.strptime(time, "%H:%M").time()
            except ValueError:
                # Try 12-hour format (02:00 PM)
                requested_time_obj = datetime.strptime(time, "%I:%M %p").time()
        except ValueError:
            return {
                "available": False,
                "message": f"Invalid time format: {time}. Please use HH:MM format.",
                "doctor": doc_info
            }
        
        is_available = False
        for slot in day_slots:
            start_str, end_str = slot.split("-")
            start_time = datetime.strptime(start_str, "%H:%M").time()
            end_time = datetime.strptime(end_str, "%H:%M").time()
            
            if start_time <= requested_time_obj < end_time:
                is_available = True
                break
        
        if is_available:
            return {
                "available": True,
                "message": f"✅ Dr. {doctor['name']} is available on {date} at {time}.",
                "doctor": doc_info,
                "date": date,
                "time": time,
                "day": day_name.capitalize()
            }
        else:
            return {
                "available": False,
                "message": f"❌ Dr. {doctor['name']} is working on {day_name}s, but not at {time}.\nAvailable slots: {', '.join(day_slots)}",
                "doctor": doc_info,
                "slots": day_slots
            }

    except Exception as e:
        logger.error(f"Error checking availability: {e}")
        return {
            "available": False,
            "message": f"Error checking availability: {str(e)}",
            "doctor": None
        }

# Gemini Function Declaration
# Note: In utils/chat.py, we pass the python function directly to Gemini SDK (google-genai).
# The SDK inspects the signature and docstring.
# We keep this dict here for reference or manual usage if needed, but it's not the primary source for the SDK.
AVAILABILITY_FUNCTION_DECLARATION = {
    "name": "check_doctor_availability",
    "description": "Check if a specific doctor is available. Can return general schedule, specific day slots, or verify a specific time.",
    "parameters": {
        "type": "object",
        "properties": {
            "doctor_name": {
                "type": "string",
                "description": "Full name of the doctor including title (e.g., 'Dr. Sarah Johnson')"
            },
            "date": {
                "type": "string",
                "description": "Optional: Date in YYYY-MM-DD format. If omitted, returns general weekly schedule."
            },
            "time": {
                "type": "string",
                "description": "Optional: Time in HH:MM format. If omitted (but date provided), returns all slots for that day."
            }
        },
        "required": ["doctor_name"]
    }
}
