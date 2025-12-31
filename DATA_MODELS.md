# Data Models Reference

## Appointment Model

When an appointment is booked, it's stored in MongoDB with this structure:

```json
{
  "appointment_id": "APT7F3A9B12",
  "patient_name": "John Doe",
  "patient_phone": "919216598210",
  "patient_email": "john@example.com",
  "doctor_id": "DR001",
  "doctor_name": "Dr. Sarah Johnson",
  "doctor_email": "sarah.johnson@hospital.com",
  "specialization": "Cardiology",
  "date": "2025-01-15",
  "time": "10:00",
  "duration": 30,
  "status": "confirmed",
  "calendar_event_id": "google_calendar_event_id_here",
  "created_at": "2025-01-01T10:00:00Z",
  "updated_at": "2025-01-01T10:00:00Z"
}
```

### Status Values:
- `confirmed` - Appointment is confirmed
- `cancelled` - Appointment was cancelled
- `completed` - Appointment was completed
- `no-show` - Patient didn't show up
- `rescheduled` - Appointment was rescheduled

## Doctor Model

Structure in `data/doctors.json`:

```json
{
  "id": "DR001",
  "name": "Dr. Sarah Johnson",
  "specialization": "Cardiology",
  "email": "sarah.johnson@hospital.com",
  "phone": "+1234567890",
  "availability": {
    "monday": ["09:00-12:00", "14:00-17:00"],
    "tuesday": ["09:00-12:00", "14:00-17:00"],
    "wednesday": ["09:00-12:00"],
    "thursday": ["09:00-12:00", "14:00-17:00"],
    "friday": ["09:00-12:00", "14:00-17:00"],
    "saturday": [],
    "sunday": []
  },
  "consultation_duration": 30
}
```

### Availability Format:
- Days are lowercase: `monday`, `tuesday`, etc.
- Time slots are in 24-hour format: `HH:MM-HH:MM`
- Multiple slots per day are in an array
- Empty array `[]` means doctor is not available that day

## Message Model (MongoDB - WhatsApp Messages)

```json
{
  "_id": "ObjectId",
  "from": "919216598210",
  "to": "hospital_whatsapp_number",
  "type": "text",
  "body": "Is Dr. Sarah available tomorrow?",
  "timestamp": "2025-01-01T10:00:00Z",
  "message_id": "wamid.xxx",
  "status": "received"
}
```

### Message Types:
- `text` - Regular text message
- `button` - Button response
- `interactive` - Interactive message response
- `template` - Template message (sent by system)

## RAG Document Chunks (Qdrant)

```json
{
  "id": "uuid",
  "vector": [0.1, 0.2, ...],  // 768-dimensional embedding
  "payload": {
    "text": "General visiting hours: 10:00 AM - 8:00 PM daily...",
    "page": 5,
    "source": "hospital_policy.pdf",
    "type": "text",
    "user_id": "hospital"
  }
}
```

## Tool Function Call Examples

### 1. Check Availability Tool

**Gemini Function Call:**
```json
{
  "name": "check_doctor_availability",
  "args": {
    "doctor_name": "Dr. Sarah Johnson",
    "date": "2025-01-15",
    "time": "10:00"
  }
}
```

**Response:**
```json
{
  "available": true,
  "message": "✅ Dr. Sarah Johnson (Cardiology) is available...",
  "doctor": {
    "id": "DR001",
    "name": "Dr. Sarah Johnson",
    "specialization": "Cardiology",
    "email": "sarah.johnson@hospital.com",
    "consultation_duration": 30
  },
  "date": "2025-01-15",
  "time": "10:00"
}
```

### 2. Book Appointment Tool

**Gemini Function Call:**
```json
{
  "name": "book_appointment",
  "args": {
    "patient_name": "John Doe",
    "patient_phone": "919216598210",
    "patient_email": "john@example.com",
    "doctor_id": "DR001",
    "doctor_name": "Dr. Sarah Johnson",
    "doctor_email": "sarah.johnson@hospital.com",
    "specialization": "Cardiology",
    "date": "2025-01-15",
    "time": "10:00",
    "duration": 30
  }
}
```

**Response:**
```json
{
  "success": true,
  "appointment_id": "APT7F3A9B12",
  "message": "✅ Appointment confirmed!...",
  "appointment": { /* full appointment object */ },
  "calendar_event_id": "google_event_id"
}
```

### 3. Send Email Tool

**Gemini Function Call:**
```json
{
  "name": "send_appointment_emails",
  "args": {
    "patient_email": "john@example.com",
    "patient_name": "John Doe",
    "doctor_email": "sarah.johnson@hospital.com",
    "doctor_name": "Dr. Sarah Johnson",
    "appointment_id": "APT7F3A9B12",
    "specialization": "Cardiology",
    "date": "2025-01-15",
    "time": "10:00",
    "duration": 30
  }
}
```

**Response:**
```json
{
  "patient_email": {
    "success": true,
    "message": "Confirmation email sent to john@example.com",
    "email_id": "gmail_message_id"
  },
  "doctor_email": {
    "success": true,
    "message": "Confirmation email sent to sarah.johnson@hospital.com",
    "email_id": "gmail_message_id"
  },
  "all_sent": true
}
```

### 4. RAG Search Tool

**Gemini Function Call:**
```json
{
  "name": "search_hospital_documents",
  "args": {
    "query": "What are the hospital visiting hours?",
    "top_k": 3,
    "score_threshold": 0.7
  }
}
```

**Response:**
```json
{
  "success": true,
  "message": "Found 2 relevant document(s)",
  "results": [
    {
      "rank": 1,
      "text": "General visiting hours: 10:00 AM - 8:00 PM daily...",
      "source": "hospital_policy.pdf",
      "page": 5,
      "score": 0.89
    }
  ],
  "context": "[Source: hospital_policy.pdf (Page 5)]:\nGeneral visiting hours...",
  "query": "What are the hospital visiting hours?"
}
```

## Conversation Flow Example

### User Query Processing:

1. **User sends WhatsApp message** → Webhook receives
2. **Message stored in MongoDB** → `messages` collection
3. **Sent to Gemini 2.5 Flash** with conversation history
4. **Gemini analyzes and decides** which tool(s) to call
5. **Tool(s) executed** → Results returned
6. **Gemini generates response** based on tool results
7. **Response sent via WhatsApp** → Stored in MongoDB

### Multi-Tool Chaining Example:

```
User: "Book appointment with Dr. Sarah tomorrow at 10 AM. 
       Name: John Doe, email: john@example.com"

Gemini → Tool Call 1: check_doctor_availability
       ↓ Result: Available ✅
       
Gemini → Tool Call 2: book_appointment
       ↓ Result: Booked with appointment_id
       
Gemini → Tool Call 3: send_appointment_emails
       ↓ Result: Emails sent ✅
       
Gemini → Final Response: "✅ Appointment confirmed!..."
```

## Database Collections

### MongoDB Collections:

1. **messages** - All WhatsApp messages (in/out)
2. **appointments** - All booked appointments
3. **user_preferences** - User preferences (optional)

### Qdrant Collections:

1. **whatsapp_bot** - Hospital document chunks with embeddings

---

For more details, see the code in respective tool files.
