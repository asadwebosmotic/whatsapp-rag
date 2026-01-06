from typing import Optional, Dict, Any, List

from fastapi import FastAPI, HTTPException, Request, Query, BackgroundTasks
from fastapi.responses import JSONResponse, PlainTextResponse
from pydantic import BaseModel
from dotenv import load_dotenv
import logging
import uvicorn
load_dotenv('.env')

from utils.security import verify_webhook_token
from utils.chat import generate_response, auto_respond_to_message
from .whatsapp_client import (
    send_text_message,
    send_template_message,
    handle_webhook_event,
    store_inbound_messages,
    fetch_messages_by_number,
    delete_messages_by_number,
    WhatsAppAPIError,
)
from .database import delete_appointments_by_number
from RAG.parsing_and_chunking import extract, chunk_pdfplumber_parsed_data
from RAG.embedding_and_store import embed_and_store_pdf, delete_points_by_filename
import os
import shutil
from fastapi import UploadFile, File


app = FastAPI(title="WhatsApp API", version="1.0.0")

logger = logging.getLogger("api")
if not logger.handlers:
    handler = logging.StreamHandler()
    formatter = logging.Formatter('%(asctime)s %(levelname)s %(name)s %(message)s')
    handler.setFormatter(formatter)
    logger.addHandler(handler)
logger.setLevel(logging.INFO)


class GetRequest(BaseModel):
    number: str
    limit: int = 0


class BulkGetRequest(BaseModel):
    numbers: List[str]
    limit: int = 0


class BulkInitiateRequest(BaseModel):
    numbers: List[str]


@app.post("/send")
async def initiate_bulk_conversations(body: BulkInitiateRequest) -> Dict[str, Any]:
    """
    Initiate conversations with contacts by sending template messages.
    Supports both single contact (array with one number) and bulk operations.
    Useful for campaigns, outreach, or starting individual conversations.
    """
    results = []
    successful = 0
    failed = 0
    
    logger.info("api.initiate-bulk start count=%s", len(body.numbers))
    
    for number in body.numbers:
        try:
            logger.info("api.initiate-bulk processing=%s", number)
            resp = send_template_message(number)
            results.append({
                "number": number,
                "success": True,
                "response": resp
            })
            successful += 1
            logger.info("api.initiate-bulk success=%s", number)
        except Exception as e:
            results.append({
                "number": number,
                "success": False,
                "error": str(e)
            })
            failed += 1
            logger.error("api.initiate-bulk failed=%s error=%s", number, str(e))
    
    logger.info("api.initiate-bulk done successful=%s failed=%s", successful, failed)
    return {
        "total": len(body.numbers),
        "successful": successful,
        "failed": failed,
        "results": results
    }


@app.post("/get")
async def get_bulk_endpoint(body: BulkGetRequest) -> Dict[str, Any]:
    """
    Retrieve messages from multiple phone numbers.
    Supports both single contact (array with one number) and bulk operations.
    """
    results = []
    total_messages = 0
    successful = 0
    failed = 0
    
    logger.info("api.get-bulk start numbers=%s limit=%s", len(body.numbers), body.limit)
    
    for number in body.numbers:
        try:
            logger.info("api.get-bulk processing=%s", number)
            items = fetch_messages_by_number(number, max(0, body.limit))
            results.append({
                "number": number,
                "success": True,
                "count": len(items),
                "messages": items
            })
            total_messages += len(items)
            successful += 1
            logger.info("api.get-bulk success=%s count=%s", number, len(items))
        except Exception as e:
            results.append({
                "number": number,
                "success": False,
                "error": str(e),
                "count": 0,
                "messages": []
            })
            failed += 1
            logger.error("api.get-bulk failed=%s error=%s", number, str(e))
    
    logger.info("api.get-bulk done successful=%s failed=%s total_messages=%s", successful, failed, total_messages)
    return {
        "total_numbers": len(body.numbers),
        "successful": successful,
        "failed": failed,
        "total_messages": total_messages,
        "results": results
    }


@app.get("/webhook")
async def webhook_verify(mode: Optional[str] = Query(None, alias="hub.mode"),
                        token: Optional[str] = Query(None, alias="hub.verify_token"),
                        challenge: Optional[str] = Query(None, alias="hub.challenge")):
    if verify_webhook_token(mode, token):
        return PlainTextResponse(content=challenge or "", status_code=200)
    raise HTTPException(status_code=403, detail="Forbidden")

@app.post("/webhook")
async def webhook_receive(request: Request):
    payload = await request.json()
    logger.info("api.webhook receive start")
    print("=== INCOMING WEBHOOK ===")
    print(payload)
    print("=======================")
    
    msgs = handle_webhook_event(payload)
    
    stored = store_inbound_messages(msgs)
    logger.info("stored messages count=%s", stored)
    
    for msg in msgs:
        msg_type = msg.get("type")
        from_number = msg.get("from")
        message_body = msg.get("body")
        
        if msg_type in ["text", "button", "interactive"] and from_number and message_body:
            print(f"📱 INCOMING MESSAGE: From {from_number} - '{message_body}'")
            logger.info("processing incoming message from=%s type=%s body=%s", from_number, msg_type, message_body)
            auto_respond_to_message(from_number, message_body)
        else:
            logger.info("ignoring non-message webhook event type=%s from=%s", msg_type, from_number)
    
    logger.info("api.webhook receive done received=%s stored=%s", len(msgs), stored)
    return JSONResponse({"received": len(msgs), "stored": stored})

# @app.post("/webhook")
# async def webhook_receive(request: Request, background_tasks: BackgroundTasks):
#     payload = await request.json()
#     logger.info("api.webhook receive start")
#     print("=== INCOMING WEBHOOK ===")
#     print(payload)
#     print("=======================")
    
#     # Offload processing to background task to ensure immediate 200 OK response
#     # This prevents WhatsApp from retrying the webhook if processing takes too long (e.g. DB timeout)
#     background_tasks.add_task(process_webhook_background, payload)
    
#     logger.info("api.webhook queued background processing")
#     return JSONResponse({"status": "processing"})


# def process_webhook_background(payload: Dict[str, Any]):
#     """
#     Process webhook data in background (sync function running in thread pool).
#     Handles message parsing, storage, and auto-response.
#     """
#     try:
#         msgs = handle_webhook_event(payload)
        
#         # This might block if DB is dowm/slow
#         stored = store_inbound_messages(msgs)
#         logger.info("stored messages count=%s", stored)
        
#         for msg in msgs:
#             msg_type = msg.get("type")
#             from_number = msg.get("from")
#             message_body = msg.get("body")
            
#             if msg_type in ["text", "button", "interactive"] and from_number and message_body:
#                 print(f"📱 INCOMING MESSAGE: From {from_number} - '{message_body}'")
#                 logger.info("processing incoming message from=%s type=%s body=%s", from_number, msg_type, message_body)
#                 auto_respond_to_message(from_number, message_body)
#             else:
#                 logger.info("ignoring non-message webhook event type=%s from=%s", msg_type, from_number)
        
#         logger.info("api.webhook background processing done received=%s stored=%s", len(msgs), stored)
#     except Exception as e:
#         logger.error("api.webhook background processing error=%s", str(e))
    

@app.delete("/delete_mongo_data/{number}")
async def delete_mongo_data(number: str):
    """Delete all entries from MongoDB for a specific phone number (messages and appointments)."""
    deleted_msgs = delete_messages_by_number(number)
    deleted_apps = delete_appointments_by_number(number)
    return {
        "success": True,
        "deleted_messages": deleted_msgs,
        "deleted_appointments": deleted_apps,
        "message": f"Deleted {deleted_msgs} messages and {deleted_apps} appointments for {number}"
    }

@app.post("/upload_pdf")
async def upload_pdf(file: UploadFile = File(...)):
    """Upload a PDF, extract text, chunk it, and store it in Qdrant collection 'whatsapp_bot'."""
    if not file.filename.endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")
    
    # Save file temporarily
    temp_dir = "temp_uploads"
    os.makedirs(temp_dir, exist_ok=True)
    temp_path = os.path.join(temp_dir, file.filename)
    
    try:
        with open(temp_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        
        # 1. Extract
        logger.info(f"Extracting text from {file.filename}...")
        extraction_result = extract(temp_path)
        
        # Format for chunking (the chunker expects a list of dictionaries with 'text' and 'metadata')
        pages_to_chunk = [
            {
                "text": page.text,
                "metadata": {
                    "page_number": page.page_number,
                    "source": page.filename
                }
            } for page in extraction_result.pages
        ]
        
        # 2. Chunk
        logger.info(f"Chunking document {file.filename}...")
        chunks = chunk_pdfplumber_parsed_data(pages_to_chunk)
        
        if not chunks:
            raise HTTPException(status_code=400, detail="No text could be extracted or chunked from the PDF.")
        
        # 3. Embed and store
        logger.info(f"Embedding and storing {len(chunks)} chunks in Qdrant...")
        embed_and_store_pdf(chunks)
        
        return {
            "success": True,
            "filename": file.filename,
            "chunks_stored": len(chunks),
            "message": f"Successfully processed and stored {len(chunks)} chunks from {file.filename} in Qdrant."
        }
    except Exception as e:
        logger.error(f"Error processing PDF {file.filename}: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error processing PDF: {str(e)}")
    finally:
        # Cleanup
        if os.path.exists(temp_path):
            os.remove(temp_path)

@app.delete("/delete_qdrant_document/{filename}")
async def delete_qdrant_document(filename: str):
    """Delete a document and all its chunks from Qdrant 'whatsapp_bot' collection."""
    success = delete_points_by_filename(filename)
    if success:
        return {"success": True, "message": f"Deleted chunks for document '{filename}' from Qdrant."}
    else:
        raise HTTPException(status_code=500, detail=f"Failed to delete chunks for document '{filename}' from Qdrant.")

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)