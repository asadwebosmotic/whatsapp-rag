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
from config import settings
import logging
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

logger = logging.getLogger(__name__)

# SMTP Configuration
SMTP_SERVER = "smtp.gmail.com"
SMTP_PORT = 587
SENDER_EMAIL = settings.HOSPITAL_EMAIL
SENDER_PASSWORD = settings.EMAIL_PASSWORD # App Password for Gmail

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
    Send appointment confirmation email using SMTP.
    """
    if not SENDER_EMAIL or not SENDER_PASSWORD:
        logger.error("SENDER_EMAIL or EMAIL_PASSWORD not found in environment")
        return {
            "success": False,
            "message": "Email selection failed: EMAIL_PASSWORD missing in configuration.",
            "email_id": None
        }

    try:
        # Create email content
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
                        
                        <p style="margin-top: 30px;">Best regards,<br>
                        <strong>Hospital Appointment System</strong></p>
                    </div>
                </body>
            </html>
            """

        # Prepare MIME message
        message = MIMEMultipart("alternative")
        message["Subject"] = subject
        message["From"] = SENDER_EMAIL
        message["To"] = recipient_email
        message.attach(MIMEText(body, "html"))

        # Send via SMTP
        with smtplib.SMTP(SMTP_SERVER, SMTP_PORT) as server:
            server.starttls()
            server.login(SENDER_EMAIL, SENDER_PASSWORD)
            server.sendmail(SENDER_EMAIL, recipient_email, message.as_string())
        
        logger.info(f"Email sent successfully to {recipient_email}")
        return {
            "success": True,
            "message": f"Confirmation email sent to {recipient_email}",
            "email_id": f"SMTP_MSG_{datetime.now().timestamp()}"
        }

    except Exception as e:
        logger.error(f"Error sending email via SMTP: {e}")
        return {
            "success": False,
            "message": f"SMTP Error: {str(e)}",
            "email_id": None
        }

from datetime import datetime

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
        "message": "Confirmation emails sent successfully to both patient and doctor." if patient_result["success"] and doctor_result["success"] else "There was an issue sending one or more confirmation emails.",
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
