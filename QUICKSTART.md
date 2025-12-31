# 🚀 Quick Start Guide

## Get Up and Running in 5 Minutes

### Step 1: Install Dependencies

```bash
pip install -r requirements.txt
python -m spacy download en_core_web_sm
```

### Step 2: Configure Environment

1. Copy `.env.example` to `.env`:
   ```bash
   cp .env.example .env
   ```

2. Edit `.env` and add your API keys (minimum required):
   ```env
   GEMINI_API_KEY=your_gemini_key_here
   WHATSAPP_ACCESS_TOKEN=your_whatsapp_token
   WHATSAPP_PHONE_NUMBER_ID=your_phone_id
   ```

### Step 3: Start Required Services

**MongoDB:**
```bash
# Windows
net start MongoDB

# Linux/Mac
sudo systemctl start mongod
```

**Qdrant (using Docker):**
```bash
docker run -p 6333:6333 qdrant/qdrant
```

### Step 4: Verify Setup

```bash
python setup_check.py
```

Fix any issues reported by the setup checker.

### Step 5: Start the Bot

```bash
uvicorn src.main:app --reload
```

Your bot is now running on `http://localhost:8000`!

### Step 6: Test Locally (Optional)

```bash
python test_tools.py
```

## 📱 Configure WhatsApp Webhook

### For Local Development (using ngrok):

1. **Install ngrok**: Download from https://ngrok.com/

2. **Start ngrok tunnel**:
   ```bash
   ngrok http 8000
   ```

3. **Copy the HTTPS URL** (e.g., `https://abc123.ngrok.io`)

4. **Configure in WhatsApp Business**:
   - Go to your Meta Developer App
   - WhatsApp → Configuration → Webhook
   - Callback URL: `https://abc123.ngrok.io/webhook`
   - Verify Token: (same as in your `.env` file)
   - Subscribe to `messages` events

### For Production:

Use your actual domain with HTTPS:
- Webhook URL: `https://yourdomain.com/webhook`

## 🧪 Test the Bot

Send a WhatsApp message to your business number:

```
User: Hi
Bot: [Sends welcome template]

User: Is Dr. Sarah Johnson available tomorrow at 10 AM?
Bot: [Checks availability and responds]

User: Please book it. My name is John, email john@email.com
Bot: [Books appointment, creates calendar event, sends emails]
```

## 🎯 Common First-Time Issues

### 1. "Cannot connect to MongoDB"
```bash
# Check if MongoDB is running
mongosh

# If not, start it
# Windows: net start MongoDB
# Linux/Mac: sudo systemctl start mongod
```

### 2. "Qdrant not accessible"
```bash
# Start Qdrant with Docker
docker run -p 6333:6333 qdrant/qdrant
```

### 3. "Invalid Gemini API key"
- Get your key from: https://makersuite.google.com/app/apikey
- Add to `.env`: `GEMINI_API_KEY=your_key_here`

### 4. "Webhook verification failed"
- Ensure `WHATSAPP_VERIFY_TOKEN` in `.env` matches Meta configuration
- Check ngrok URL is correct and HTTPS

### 5. "Google Calendar not working"
- Download service account JSON from Google Cloud
- Save as `credentials.json` in project root
- Enable Calendar API in Google Cloud Console

## 📚 Next Steps

1. **Add Your Doctors**: Edit `data/doctors.json` with your hospital's doctors
2. **Upload Documents**: Use RAG scripts to upload hospital policy documents
3. **Customize Responses**: Modify system instruction in `utils/chat.py`
4. **Add More Tools**: Create new tools in `tools/` directory

## 🆘 Need Help?

- Check full README.md for detailed documentation
- Review logs in console output
- Run `python setup_check.py` to diagnose issues
- Ensure all environment variables are set correctly

---

**Happy coding! 🎉**
