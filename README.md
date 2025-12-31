# Hospital WhatsApp Customer Care Bot with AI Orchestration

A sophisticated WhatsApp-based customer care system for hospitals powered by **Gemini 2.5 Flash** with intelligent tool orchestration. The bot can check doctor availability, book appointments, send confirmation emails, and answer hospital-related questions using RAG (Retrieval-Augmented Generation).

## 🌟 Features

### Core Capabilities
- ✅ **Doctor Availability Checking** - Check if doctors are available on specific dates/times
- 📅 **Appointment Booking** - Book appointments with Google Calendar integration
- 📧 **Email Confirmations** - Automatic confirmation emails to patients and doctors via Gmail API
- 🔍 **RAG-based Q&A** - Answer hospital policy questions using uploaded documents (Qdrant)
- 🤖 **AI Orchestration** - Gemini 2.5 Flash decides which tools to call based on user queries

### Architecture

```
User (WhatsApp) → Webhook → Gemini 2.5 Flash (Orchestrator)
                                    ↓
                    [Decides which tool to call]
                                    ↓
            ┌───────────┬───────────┬───────────┐
            ↓           ↓           ↓           ↓
    check_doctor   book_appointment  send_email  rag_search
    availability   (Google Calendar) (Gmail API) (Qdrant)
```

## 📋 Prerequisites

- Python 3.9 or higher
- MongoDB (running locally or cloud instance)
- Qdrant (vector database for RAG)
- WhatsApp Business API account
- Google Cloud Project with Calendar and Gmail APIs enabled
- Gemini API key

## 🚀 Installation

### 1. Clone and Setup

```bash
cd whatsapp_bot_mongo
python -m venv venv
venv\Scripts\activate  # On Windows
# or
source venv/bin/activate  # On Linux/Mac
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Download spaCy Model (for RAG)

```bash
python -m spacy download en_core_web_sm
```

### 4. Environment Configuration

Copy `.env.example` to `.env` and fill in your credentials:

```bash
cp .env.example .env
```

**Edit `.env` with your actual values:**

```env
# WhatsApp Configuration
WHATSAPP_PHONE_NUMBER_ID=your_phone_number_id
WHATSAPP_ACCESS_TOKEN=your_access_token
WHATSAPP_VERIFY_TOKEN=your_verify_token

# MongoDB
MONGO_URI=mongodb://localhost:27017/
MONGO_DB_NAME=whatsapp_bot

# Gemini AI
GEMINI_API_KEY=your_gemini_api_key

# Google Services (Calendar & Gmail)
GOOGLE_SERVICE_ACCOUNT_FILE=credentials.json
HOSPITAL_EMAIL=noreply@yourhospital.com

# Qdrant Vector Database
QDRANT_HOST=localhost
QDRANT_PORT=6333
```

### 5. Google Cloud Setup

#### A. Create Service Account

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a new project or select existing
3. Enable **Google Calendar API** and **Gmail API**
4. Create a **Service Account**:
   - IAM & Admin → Service Accounts → Create Service Account
   - Grant necessary permissions
   - Create JSON key and download as `credentials.json`
5. Place `credentials.json` in the project root directory

#### B. Domain-Wide Delegation (for Gmail)

1. In Service Account details, enable "Domain-wide Delegation"
2. Note the Client ID
3. In Google Workspace Admin:
   - Security → API Controls → Domain-wide Delegation
   - Add Client ID with scopes:
     - `https://www.googleapis.com/auth/calendar`
     - `https://www.googleapis.com/auth/gmail.send`

### 6. Setup MongoDB

Ensure MongoDB is running:

```bash
# Check if MongoDB is running
mongosh

# Or start MongoDB service
# Windows:
net start MongoDB

# Linux/Mac:
sudo systemctl start mongod
```

### 7. Setup Qdrant

**Option A: Using Docker (Recommended)**
```bash
docker run -p 6333:6333 qdrant/qdrant
```

**Option B: Local Installation**
```bash
# Download from https://qdrant.tech/documentation/quick-start/
# Or use Docker as shown above
```

## 📚 Usage

### Start the Server

```bash
uvicorn src.main:app --reload
```

The server will start on `http://localhost:8000`

### Configure WhatsApp Webhook

1. Go to your WhatsApp Business App settings
2. Set webhook URL: `https://your-domain.com/webhook`
3. Set verify token to match your `WHATSAPP_VERIFY_TOKEN`
4. Subscribe to `messages` webhook event

### Upload Hospital Documents (RAG)

To enable the bot to answer hospital policy questions:

```python
from RAG.parsing_and_chunking import parse_and_chunk_pdf
from RAG.embedding_and_store import embed_and_store_pdf

# Parse and chunk your hospital documents
chunks = parse_and_chunk_pdf("path/to/hospital_policy.pdf")

# Embed and store in Qdrant
embed_and_store_pdf(chunks, user_id="hospital")
```

## 💬 Example Conversations

### Example 1: Check Doctor Availability

```
User: Is Dr. Sarah Johnson available tomorrow at 10 AM?

Bot: ✅ Dr. Sarah Johnson (Cardiology) is available on January 15, 2025 at 10:00 AM.
     Would you like to book an appointment?
```

### Example 2: Book Appointment

```
User: Yes, please book it for me. My name is John Doe, email john@example.com

Bot: ✅ Appointment confirmed!
     
     Doctor: Dr. Sarah Johnson (Cardiology)
     Date: January 15, 2025
     Time: 10:00 AM
     Duration: 30 minutes
     Appointment ID: APT7F3A9B12
     
     Confirmation emails sent to you and the doctor.
     Calendar invites have been sent.
```

### Example 3: Hospital Information (RAG)

```
User: What are the hospital visiting hours?

Bot: According to hospital policy:
     
     General visiting hours: 10:00 AM - 8:00 PM daily
     ICU visiting hours: 11:00 AM - 12:00 PM, 5:00 PM - 6:00 PM
     
     Special arrangements can be made for emergencies.
```

## 🛠️ Project Structure

```
whatsapp_bot_mongo/
├── data/
│   └── doctors.json          # Doctor information database
├── RAG/
│   ├── parsing_and_chunking.py
│   └── embedding_and_store.py
├── src/
│   ├── main.py              # FastAPI application
│   ├── database.py          # MongoDB operations
│   └── whatsapp_client.py   # WhatsApp API client
├── tools/
│   ├── availability_tool.py  # Check doctor availability
│   ├── booking_tool.py       # Book appointments (Calendar)
│   ├── email_tool.py         # Send emails (Gmail)
│   └── rag_tool.py           # RAG search (Qdrant)
├── utils/
│   ├── chat.py               # Gemini orchestration logic
│   ├── model_config.py
│   └── security.py
├── config.py                 # Configuration management
├── requirements.txt
└── .env.example
```

## 🔧 Configuration Files

### `data/doctors.json`

Define your doctors with their availability:

```json
{
  "doctors": [
    {
      "id": "DR001",
      "name": "Dr. Sarah Johnson",
      "specialization": "Cardiology",
      "email": "sarah.johnson@hospital.com",
      "availability": {
        "monday": ["09:00-12:00", "14:00-17:00"],
        "tuesday": ["09:00-12:00", "14:00-17:00"]
      },
      "consultation_duration": 30
    }
  ]
}
```

## 🔐 Security Notes

- Never commit `.env` file to version control
- Keep `credentials.json` secure and do not share
- Use environment variables for all sensitive data
- Enable webhook signature verification in production
- Use HTTPS for webhook endpoints in production

## 🐛 Troubleshooting

### Common Issues

1. **Gmail not sending**
   - Verify service account has domain-wide delegation
   - Check scopes are correctly configured
   - Ensure `HOSPITAL_EMAIL` is a valid domain email

2. **Calendar invites not creating**
   - Verify Calendar API is enabled
   - Check service account credentials

3. **RAG not finding documents**
   - Ensure Qdrant is running on correct port
   - Check documents are uploaded using RAG scripts
   - Verify collection name matches configuration

4. **Gemini function calling not working**
   - Verify GEMINI_API_KEY is valid
   - Check you have access to gemini-2.0-flash-exp model
   - Review logs for specific errors

## 📊 Monitoring

Check logs for debugging:

```bash
# Application logs show function calls and responses
tail -f logs/app.log

# Or check console output when running with --reload
```

## 🤝 Contributing

Feel free to enhance the bot with additional tools:

1. Create new tool in `tools/` directory
2. Define Gemini function declaration
3. Add tool to `AVAILABLE_TOOLS` in `utils/chat.py`
4. Map function in `TOOL_FUNCTIONS` dictionary

## 📄 License

MIT License

## 📞 Support

For issues or questions, please check:
- MongoDB connection
- Qdrant service status
- WhatsApp webhook configuration
- Google Cloud API enablement
- Environment variable configuration

---

**Built with ❤️ for better hospital patient care**
