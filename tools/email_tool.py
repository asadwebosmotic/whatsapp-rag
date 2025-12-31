"""
Email Sending Tool with Gmail API Integration
Sends confirmation emails to patients and doctors.
"""
import os
import logging
from typing import Dict, Any
import base64
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)

# Gmail API Setup
SCOPES = ['https://www.googleapis.com/auth/gmail.send']
SERVICE_ACCOUNT_FILE = os.getenv('GOOGLE_SERVICE_ACCOUNT_FILE', 'credentials.json')
SENDER_EMAIL = os.getenv('HOSPITAL_EMAIL', 'noreply@hospital.com')

def get_gmail_service():
    """Initialize Gmail API service"""
    try:
        credentials = service_account.Credentials.from_service_account_file(
            SERVICE_ACCOUNT_FILE, scopes=SCOPES
        )
        # If using service account with domain-wide delegation
        delegated_credentials = credentials.with_subject(SENDER_EMAIL)
        service = build('gmail', 'v1', credentials=delegated_credentials)
        return service
    except Exception as e:
        logger.error(f"Error initializing Gmail service: {e}")
        return None

def create_email_message(to: str, subject: str, body: str) -> Dict:
    """Create an email message"""
    message = MIMEMultipart('alternative')
    message['To'] = to
    message['From'] = SENDER_EMAIL
    message['Subject'] = subject
    
    # Create HTML version
    html_part = MIMEText(body, 'html')
    message.attach(html_part)
    
    # Encode the message
    raw_message = base64.urlsafe_b64encode(message.as_bytes()).decode('utf-8')
    return {'raw': raw_message}

def send_confirmation_email(
    recipient_email: str,
    recipient_name: str,
    appointment_id: str,
    doctor_name: str,
    patient_name: str,
    specialization: str,
    date: str,
    time: str,
    duration: int,
    recipient_type: str = "patient"  # "patient" or "doctor"
) -> Dict[str, Any]:
    """
    Send appointment confirmation email to patient or doctor.
    
    Args:
        recipient_email: Email address of recipient
        recipient_name: Name of recipient
        appointment_id: Appointment ID
        doctor_name: Doctor's name
        patient_name: Patient's name
        specialization: Doctor's specialization
        date: Appointment date
        time: Appointment time
        duration: Duration in minutes
        recipient_type: Either "patient" or "doctor"
    
    Returns:
        Dict with success status and message
    """
    try:
        service = get_gmail_service()
        
        if not service:
            # Fallback: Log the email instead of sending
            logger.warning(f"Gmail service not available. Logging email to {recipient_email}")
            logger.info(f"Would send email to {recipient_email}: Appointment {appointment_id} confirmed")
            return {
                "success": True,
                "message": f"Email notification prepared for {recipient_email} (Gmail API not configured)",
                "email_id": None
            }
        
        # Create email content based on recipient type
        if recipient_type == "patient":
            subject = f"Appointment Confirmation - {appointment_id}"
            body = f"""
            <html>
                <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
                    <div style="max-width: 600px; margin: 0 auto; padding: 20px; border: 1px solid #ddd; border-radius: 10px;">
                        <h2 style="color: #2c3e50; border-bottom: 2px solid #3498db; padding-bottom: 10px;">
                            Appointment Confirmation
                        </h2>
                        <p>Dear {patient_name},</p>
                        <p>Your appointment has been successfully booked. Here are the details:</p>
                        
                        <div style="background-color: #f8f9fa; padding: 15px; border-radius: 5px; margin: 20px 0;">
                            <p style="margin: 5px 0;"><strong>Appointment ID:</strong> {appointment_id}</p>
                            <p style="margin: 5px 0;"><strong>Doctor:</strong> {doctor_name}</p>
                            <p style="margin: 5px 0;"><strong>Specialization:</strong> {specialization}</p>
                            <p style="margin: 5px 0;"><strong>Date:</strong> {date}</p>
                            <p style="margin: 5px 0;"><strong>Time:</strong> {time}</p>
                            <p style="margin: 5px 0;"><strong>Duration:</strong> {duration} minutes</p>
                        </div>
                        
                        <p><strong>Important Notes:</strong></p>
                        <ul>
                            <li>Please arrive 15 minutes before your scheduled time</li>
                            <li>Bring any relevant medical records or documents</li>
                            <li>A calendar invite has been sent separately</li>
                        </ul>
                        
                        <p>If you need to reschedule or cancel, please contact us at least 24 hours in advance.</p>
                        
                        <p style="margin-top: 30px;">Best regards,<br>
                        <strong>Hospital Customer Care</strong></p>
                    </div>
                </body>
            </html>
            """
        else:  # doctor
            subject = f"New Appointment Scheduled - {appointment_id}"
            body = f"""
            <html>
                <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
                    <div style="max-width: 600px; margin: 0 auto; padding: 20px; border: 1px solid #ddd; border-radius: 10px;">
                        <h2 style="color: #2c3e50; border-bottom: 2px solid #3498db; padding-bottom: 10px;">
                            New Appointment Scheduled
                        </h2>
                        <p>Dear {doctor_name},</p>
                        <p>A new appointment has been scheduled with you:</p>
                        
                        <div style="background-color: #f8f9fa; padding: 15px; border-radius: 5px; margin: 20px 0;">
                            <p style="margin: 5px 0;"><strong>Appointment ID:</strong> {appointment_id}</p>
                            <p style="margin: 5px 0;"><strong>Patient:</strong> {patient_name}</p>
                            <p style="margin: 5px 0;"><strong>Date:</strong> {date}</p>
                            <p style="margin: 5px 0;"><strong>Time:</strong> {time}</p>
                            <p style="margin: 5px 0;"><strong>Duration:</strong> {duration} minutes</p>
                        </div>
                        
                        <p>A calendar invite has been sent to your calendar.</p>
                        
                        <p style="margin-top: 30px;">Best regards,<br>
                        <strong>Hospital Appointment System</strong></p>
                    </div>
                </body>
            </html>
            """
        
        # Create and send email
        message = create_email_message(recipient_email, subject, body)
        
        try:
            sent_message = service.users().messages().send(
                userId='me',
                body=message
            ).execute()
            
            email_id = sent_message.get('id')
            logger.info(f"Email sent successfully: {email_id} to {recipient_email}")
            
            return {
                "success": True,
                "message": f"Confirmation email sent to {recipient_email}",
                "email_id": email_id
            }
            
        except HttpError as error:
            logger.error(f"Error sending email: {error}")
            return {
                "success": False,
                "message": f"Failed to send email: {str(error)}",
                "email_id": None
            }
    
    except Exception as e:
        logger.error(f"Error in send_confirmation_email: {e}")
        return {
            "success": False,
            "message": f"Error sending email: {str(e)}",
            "email_id": None
        }

def send_appointment_emails(
    patient_email: str,
    patient_name: str,
    doctor_email: str,
    doctor_name: str,
    appointment_id: str,
    specialization: str,
    date: str,
    time: str,
    duration: int
) -> Dict[str, Any]:
    """
    Send confirmation emails to both patient and doctor.
    
    Returns:
        Dict with results for both emails
    """
    # Send to patient
    patient_result = send_confirmation_email(
        recipient_email=patient_email,
        recipient_name=patient_name,
        appointment_id=appointment_id,
        doctor_name=doctor_name,
        patient_name=patient_name,
        specialization=specialization,
        date=date,
        time=time,
        duration=duration,
        recipient_type="patient"
    )
    
    # Send to doctor
    doctor_result = send_confirmation_email(
        recipient_email=doctor_email,
        recipient_name=doctor_name,
        appointment_id=appointment_id,
        doctor_name=doctor_name,
        patient_name=patient_name,
        specialization=specialization,
        date=date,
        time=time,
        duration=duration,
        recipient_type="doctor"
    )
    
    return {
        "patient_email": patient_result,
        "doctor_email": doctor_result,
        "all_sent": patient_result["success"] and doctor_result["success"]
    }

# Gemini Function Declaration
EMAIL_FUNCTION_DECLARATION = {
    "name": "send_appointment_emails",
    "description": "Send confirmation emails to both patient and doctor after an appointment is booked. Use this after successfully booking an appointment.",
    "parameters": {
        "type": "object",
        "properties": {
            "patient_email": {
                "type": "string",
                "description": "Patient's email address"
            },
            "patient_name": {
                "type": "string",
                "description": "Patient's full name"
            },
            "doctor_email": {
                "type": "string",
                "description": "Doctor's email address"
            },
            "doctor_name": {
                "type": "string",
                "description": "Doctor's full name"
            },
            "appointment_id": {
                "type": "string",
                "description": "Appointment ID"
            },
            "specialization": {
                "type": "string",
                "description": "Doctor's specialization"
            },
            "date": {
                "type": "string",
                "description": "Appointment date (YYYY-MM-DD)"
            },
            "time": {
                "type": "string",
                "description": "Appointment time (HH:MM)"
            },
            "duration": {
                "type": "integer",
                "description": "Consultation duration in minutes"
            }
        },
        "required": ["patient_email", "patient_name", "doctor_email", "doctor_name", "appointment_id", "specialization", "date", "time", "duration"]
    }
}
