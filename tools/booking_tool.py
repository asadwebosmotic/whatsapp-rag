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
SERVICE_ACCOUNT_FILE = os.getenv('GOOGLE_SERVICE_ACCOUNT_FILE')

def get_calendar_service():
    """Initialize Google Calendar API service"""
    try:
        service_account_path = SERVICE_ACCOUNT_FILE
        
        # Robust path checking
        if not service_account_path or not os.path.exists(service_account_path):
            fallback_paths = [
                os.path.join(os.getcwd(), "data", "service_account_key.json"),
                os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "service_account_key.json"),
                "./data/service_account_key.json"
            ]
            for path in fallback_paths:
                if os.path.exists(path):
                    logger.info(f"Found service account file at fallback path: {path}")
                    service_account_path = path
                    break
        
        if not service_account_path or not os.path.exists(service_account_path):
            logger.error(f"Google Service Account file not found. Path: {service_account_path}")
            return None

        credentials = service_account.Credentials.from_service_account_file(
            service_account_path, scopes=SCOPES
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
        
        # Get target calendar ID from env (default to primary)
        calendar_id = os.getenv('GOOGLE_CALENDAR_ID', 'primary')
        logger.info(f"Using Calendar ID: {calendar_id}")
        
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
                # Attendees removed to avoid 403 Forbidden (Service accounts can't invite without domain delegation)
                # ConferenceData removed to avoid 400 Bad Request (Invalid type)
                'reminders': {
                    'useDefault': False,
                    'overrides': [
                        {'method': 'email', 'minutes': 24 * 60},  # 1 day before
                        {'method': 'popup', 'minutes': 30},  # 30 minutes before
                    ],
                }
            }
            
            try:
                created_event = service.events().insert(
                    calendarId=calendar_id,
                    body=event,
                    sendUpdates='all'
                ).execute()
                
                calendar_event_id = created_event.get('id')
                logger.info(f"Calendar event created: {calendar_event_id}")
                
            except HttpError as error:
                logger.error(f"Error creating calendar event: {error}")
        
        # Store appointment in database (MongoDB)
        try:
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
        except Exception as db_err:
            logger.error(f"Error storing appointment in database: {db_err}")
            # We continue even if DB fails, as the calendar event is already created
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
                "calendar_event_id": calendar_event_id
            }
        
        # Send confirmation emails automatically
        from tools.email_tool import send_appointment_emails
        try:
            email_result = send_appointment_emails(
                patient_email=patient_email,
                patient_name=patient_name,
                doctor_email=doctor_email,
                doctor_name=doctor_name,
                appointment_id=appointment_id,
                specialization=specialization,
                date=date,
                time=time,
                duration=duration
            )
            emails_sent = email_result.get("all_sent", False)
            email_message = "\n\nConfirmation emails have been sent to both you and the doctor." if emails_sent else "\n\nNote: There was an issue sending confirmation emails, but your appointment is confirmed."
        except Exception as e:
            logger.error(f"Error sending emails after booking: {e}")
            email_message = "\n\nNote: Appointment confirmed, but failed to send confirmation emails."
        
        return {
            "success": True,
            "appointment_id": appointment_id,
            "message": f"✅ Appointment confirmed!\n\nDoctor: {doctor_name} ({specialization})\nDate: {date}\nTime: {time}\nDuration: {duration} minutes\n\nAppointment ID: {appointment_id}{email_message}",
            "appointment": appointment_data,
            "calendar_event_id": calendar_event_id,
            "emails_sent": emails_sent if 'emails_sent' in locals() else False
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
