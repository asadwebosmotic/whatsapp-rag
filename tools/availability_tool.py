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
    date: str,  # Format: YYYY-MM-DD
    time: str   # Format: HH:MM
) -> Dict[str, Any]:
    """
    Check if a doctor is available at the specified date and time.
    
    Args:
        doctor_name: Name of the doctor (e.g., "Dr. Sarah Johnson")
        date: Date in YYYY-MM-DD format
        time: Time in HH:MM format (24-hour)
    
    Returns:
        Dict with availability status, doctor details, and message
    """
    try:
        doctors_data = load_doctors_data()
        
        # Find the doctor
        doctor = None
        for doc in doctors_data.get("doctors", []):
            if doc["name"].lower() == doctor_name.lower():
                doctor = doc
                break
        
        if not doctor:
            return {
                "available": False,
                "message": f"Doctor '{doctor_name}' not found in our system.",
                "doctor": None
            }
        
        # Parse the date to get day of week
        try:
            date_obj = datetime.strptime(date, "%Y-%m-%d")
            day_name = date_obj.strftime("%A").lower()
        except ValueError:
            return {
                "available": False,
                "message": f"Invalid date format: {date}. Please use YYYY-MM-DD format.",
                "doctor": None
            }
        
        # Check if doctor works on that day
        availability = doctor.get("availability", {})
        day_slots = availability.get(day_name, [])
        
        if not day_slots:
            return {
                "available": False,
                "message": f"Dr. {doctor['name']} is not available on {day_name.capitalize()}s.",
                "doctor": {
                    "name": doctor["name"],
                    "specialization": doctor["specialization"],
                    "id": doctor["id"]
                }
            }
        
        # Check if the requested time falls within any available slot
        try:
            requested_time_obj = datetime.strptime(time, "%H:%M").time()
        except ValueError:
            return {
                "available": False,
                "message": f"Invalid time format: {time}. Please use HH:MM format (24-hour).",
                "doctor": None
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
                "message": f"✅ Dr. {doctor['name']} ({doctor['specialization']}) is available on {date} at {time}.",
                "doctor": {
                    "id": doctor["id"],
                    "name": doctor["name"],
                    "specialization": doctor["specialization"],
                    "email": doctor["email"],
                    "consultation_duration": doctor["consultation_duration"]
                },
 "date": date,
                "time": time,
                "day": day_name.capitalize()
            }
        else:
            available_slots_str = ", ".join(day_slots)
            return {
                "available": False,
                "message": f"❌ Dr. {doctor['name']} is not available at {time} on {day_name.capitalize()}s. Available slots: {available_slots_str}",
                "doctor": {
                    "name": doctor["name"],
                    "specialization": doctor["specialization"],
                    "id": doctor["id"]
                },
                "available_slots": day_slots
            }
    
    except Exception as e:
        logger.error(f"Error checking availability: {e}")
        return {
            "available": False,
            "message": f"Error checking availability: {str(e)}",
            "doctor": None
        }

# Gemini Function Declaration
AVAILABILITY_FUNCTION_DECLARATION = {
    "name": "check_doctor_availability",
    "description": "Check if a specific doctor is available on a given date and time. Use this when a user asks about doctor availability or wants to know if a doctor is free for an appointment.",
    "parameters": {
        "type": "object",
        "properties": {
            "doctor_name": {
                "type": "string",
                "description": "Full name of the doctor including title (e.g., 'Dr. Sarah Johnson')"
            },
            "date": {
                "type": "string",
                "description": "Date in YYYY-MM-DD format"
            },
            "time": {
                "type": "string",
                "description": "Time in HH:MM format using 24-hour notation (e.g., '10:00' for 10 AM, '14:30' for 2:30 PM)"
            }
        },
        "required": ["doctor_name", "date", "time"]
    }
}
