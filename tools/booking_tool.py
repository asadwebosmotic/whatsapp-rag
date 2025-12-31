"""
Appointment Booking Tool with Google Calendar Integration
Books appointments and creates calendar events for both patient and doctor.
"""
import os
import logging
from datetime import datetime, timedelta
from typing import Dict, Any
import uuid
from google.oauth2.credentials import Credentials
from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)

# Google Calendar API Setup
SCOPES = ['https://www.googleapis.com/auth/calendar']
SERVICE_ACCOUNT_FILE = os.getenv('GOOGLE_SERVICE_ACCOUNT_FILE', 'credentials.json')

def get_calendar_service():
    """Initialize Google Calendar API service"""
    try:
        credentials = service_account.Credentials.from_service_account_file(
            SERVICE_ACCOUNT_FILE, scopes=SCOPES
        )
        service = build('calendar', 'v3', credentials=credentials)
        return service
    except Exception as e:
        logger.error(f"Error initializing Calendar service: {e}")
        return None

def book_appointment(
    patient_name: str,
    patient_phone: str,
    patient_email: str,
    doctor_id: str,
    doctor_name: str,
    doctor_email: str,
    specialization: str,
    date: str,  # YYYY-MM-DD
    time: str,  # HH:MM
    duration: int = 30  # minutes
) -> Dict[str, Any]:
    """
    Book an appointment and create Google Calendar events.
    
    Args:
        patient_name: Patient's full name
        patient_phone: Patient's phone number
        patient_email: Patient's email
        doctor_id: Doctor's ID
        doctor_name: Doctor's full name
        doctor_email: Doctor's email
        specialization: Doctor's specialization
        date: Appointment date (YYYY-MM-DD)
        time: Appointment time (HH:MM)
        duration: Consultation duration in minutes
    
    Returns:
        Dict with booking status, appointment details, and calendar event IDs
    """
    try:
        # Generate appointment ID
        appointment_id = f"APT{uuid.uuid4().hex[:8].upper()}"
        
        # Parse date and time
        appointment_datetime = datetime.strptime(f"{date} {time}", "%Y-%m-%d %H:%M")
        end_datetime = appointment_datetime + timedelta(minutes=duration)
        
        # Create calendar event
        service = get_calendar_service()
        calendar_event_id = None
        
        if service:
            event = {
                'summary': f'Appointment: {patient_name} with {doctor_name}',
                'location': 'Hospital',
                'description': f'''
Appointment Details:
- Patient: {patient_name}
- Phone: {patient_phone}
- Doctor: {doctor_name}
- Specialization: {specialization}
- Appointment ID: {appointment_id}
                '''.strip(),
                'start': {
                    'dateTime': appointment_datetime.isoformat(),
                    'timeZone': 'Asia/Kolkata',
                },
                'end': {
                    'dateTime': end_datetime.isoformat(),
                    'timeZone': 'Asia/Kolkata',
                },
                'attendees': [
                    {'email': patient_email},
                    {'email': doctor_email},
                ],
                'reminders': {
                    'useDefault': False,
                    'overrides': [
                        {'method': 'email', 'minutes': 24 * 60},  # 1 day before
                        {'method': 'popup', 'minutes': 30},  # 30 minutes before
                    ],
                },
                'conferenceData': {
                    'createRequest': {
                        'requestId': appointment_id,
                        'conferenceSolutionKey': {'type': 'hangoutsMeet'}
                    }
                }
            }
            
            try:
                created_event = service.events().insert(
                    calendarId='primary',
                    body=event,
                    sendUpdates='all',
                    conferenceDataVersion=1
                ).execute()
                
                calendar_event_id = created_event.get('id')
                logger.info(f"Calendar event created: {calendar_event_id}")
                
            except HttpError as error:
                logger.error(f"Error creating calendar event: {error}")
        
        # Store appointment in database (MongoDB)
        from src.database import store_appointment
        appointment_data = {
            "appointment_id": appointment_id,
            "patient_name": patient_name,
            "patient_phone": patient_phone,
            "patient_email": patient_email,
            "doctor_id": doctor_id,
            "doctor_name": doctor_name,
            "doctor_email": doctor_email,
            "specialization": specialization,
            "date": date,
            "time": time,
            "duration": duration,
            "status": "confirmed",
            "calendar_event_id": calendar_event_id,
            "created_at": datetime.utcnow().isoformat()
        }
        
        store_appointment(appointment_data)
        
        return {
            "success": True,
            "appointment_id": appointment_id,
            "message": f"✅ Appointment confirmed!\n\nDoctor: {doctor_name} ({specialization})\nDate: {date}\nTime: {time}\nDuration: {duration} minutes\n\nAppointment ID: {appointment_id}",
            "appointment": appointment_data,
            "calendar_event_id": calendar_event_id
        }
    
    except Exception as e:
        logger.error(f"Error booking appointment: {e}")
        return {
            "success": False,
            "message": f"Failed to book appointment: {str(e)}",
            "appointment_id": None
        }

# Gemini Function Declaration
BOOKING_FUNCTION_DECLARATION = {
    "name": "book_appointment",
    "description": "Book an appointment with a doctor and create calendar events for both patient and doctor. Use this when a user confirms they want to book an appointment after checking availability.",
    "parameters": {
        "type": "object",
        "properties": {
            "patient_name": {
                "type": "string",
                "description": "Patient's full name"
            },
            "patient_phone": {
                "type": "string",
                "description": "Patient's phone number with country code (e.g., '919216598210')"
            },
            "patient_email": {
                "type": "string",
                "description": "Patient's email address"
            },
            "doctor_id": {
                "type": "string",
                "description": "Doctor's ID (e.g., 'DR001')"
            },
            "doctor_name": {
                "type": "string",
                "description": "Doctor's full name including title"
            },
            "doctor_email": {
                "type": "string",
                "description": "Doctor's email address"
            },
            "specialization": {
                "type": "string",
                "description": "Doctor's specialization"
            },
            "date": {
                "type": "string",
                "description": "Appointment date in YYYY-MM-DD format"
            },
            "time": {
                "type": "string",
                "description": "Appointment time in HH:MM format (24-hour)"
            },
            "duration": {
                "type": "integer",
                "description": "Consultation duration in minutes (default: 30)"
            }
        },
        "required": ["patient_name", "patient_phone", "patient_email", "doctor_id", "doctor_name", "doctor_email", "specialization", "date", "time"]
    }
}
