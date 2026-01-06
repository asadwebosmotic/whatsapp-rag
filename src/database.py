"""
Database utilities for storing appointments and managing MongoDB operations.
"""
import os
import logging
from typing import Dict, Any, List, Optional
from pymongo import MongoClient
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)

# MongoDB Configuration
MONGO_URI = os.getenv('MONGO_URI', 'mongodb://localhost:27017/')
DB_NAME = os.getenv('MONGO_DB_NAME', 'chat_db')

# Initialize MongoDB client
try:
    mongo_client = MongoClient(MONGO_URI)
    db = mongo_client[DB_NAME]
    appointments_collection = db['appointments']
    logger.info(f"Database initialized: {DB_NAME}")
except Exception as e:
    logger.error(f"Error initializing database: {e}")
    db = None
    appointments_collection = None

def store_appointment(appointment_data: Dict[str, Any]) -> bool:
    """
    Store appointment data in MongoDB.
    
    Args:
        appointment_data: Dictionary containing appointment details
    
    Returns:
        bool: True if successful, False otherwise
    """
    try:
        if appointments_collection is None:
            logger.error("Appointments collection not initialized")
            return False
        
        # Add timestamp if not present
        if 'created_at' not in appointment_data:
            appointment_data['created_at'] = datetime.utcnow().isoformat()
        
        result = appointments_collection.insert_one(appointment_data)
        # Remove the generated _id to prevent JSON serialization issues in tool calling loops
        appointment_data.pop("_id", None)
        logger.info(f"Appointment stored: {appointment_data['appointment_id']} (MongoDB ID: {result.inserted_id})")
        return True
    
    except Exception as e:
        logger.error(f"Error storing appointment: {e}")
        return False

def get_appointment_by_id(appointment_id: str) -> Optional[Dict[str, Any]]:
    """
    Retrieve appointment by appointment ID.
    
    Args:
        appointment_id: Appointment ID
    
    Returns:
        Dict with appointment data or None if not found
    """
    try:
        if appointments_collection is None:
            return None
        
        appointment = appointments_collection.find_one(
            {"appointment_id": appointment_id},
            {"_id": 0}  # Exclude MongoDB's internal ID
        )
        return appointment
    
    except Exception as e:
        logger.error(f"Error retrieving appointment: {e}")
        return None

def get_appointments_by_patient(patient_phone: str) -> List[Dict[str, Any]]:
    """
    Get all appointments for a specific patient.
    
    Args:
        patient_phone: Patient's phone number
    
    Returns:
        List of appointment dictionaries
    """
    try:
        if appointments_collection is None:
            return []
        
        appointments = list(appointments_collection.find(
            {"patient_phone": patient_phone},
            {"_id": 0}
        ).sort("created_at", -1))
        
        return appointments
    
    except Exception as e:
        logger.error(f"Error retrieving patient appointments: {e}")
        return []

def get_appointments_by_doctor(doctor_id: str, date: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    Get all appointments for a specific doctor.
    
    Args:
        doctor_id: Doctor's ID
        date: Optional date filter (YYYY-MM-DD)
    
    Returns:
        List of appointment dictionaries
    """
    try:
        if appointments_collection is None:
            return []
        
        query = {"doctor_id": doctor_id}
        if date:
            query["date"] = date
        
        appointments = list(appointments_collection.find(
            query,
            {"_id": 0}
        ).sort("date", 1).sort("time", 1))
        
        return appointments
    
    except Exception as e:
        logger.error(f"Error retrieving doctor appointments: {e}")
        return []

def update_appointment_status(appointment_id: str, new_status: str) -> bool:
    """
    Update the status of an appointment.
    
    Args:
        appointment_id: Appointment ID
        new_status: New status (e.g., 'confirmed', 'cancelled', 'completed')
    
    Returns:
        bool: True if successful, False otherwise
    """
    try:
        if appointments_collection is None:
            return False
        
        result = appointments_collection.update_one(
            {"appointment_id": appointment_id},
            {
                "$set": {
                    "status": new_status,
                    "updated_at": datetime.utcnow().isoformat()
                }
            }
        )
        
        if result.modified_count > 0:
            logger.info(f"Appointment {appointment_id} status updated to: {new_status}")
            return True
        else:
            logger.warning(f"No appointment found with ID: {appointment_id}")
            return False
    
    except Exception as e:
        logger.error(f"Error updating appointment status: {e}")
        return False
def delete_appointments_by_number(patient_phone: str) -> int:
    """
    Delete all appointments for a specific patient phone number.
    Returns the number of deleted documents.
    """
    try:
        if appointments_collection is None:
            return 0
        
        result = appointments_collection.delete_many({"patient_phone": patient_phone})
        logger.info(f"Deleted {result.deleted_count} appointments for: {patient_phone}")
        return result.deleted_count
    
    except Exception as e:
        logger.error(f"Error deleting appointments: {e}")
        return 0
