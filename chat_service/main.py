import os
import json
import uuid
from datetime import datetime
from typing import List, Optional, Dict, Any

from fastapi import FastAPI, Depends, HTTPException, Header, Response, status
from fastapi.responses import StreamingResponse, PlainTextResponse, JSONResponse
from pydantic import BaseModel, Field, ConfigDict
from sqlalchemy import create_engine, Column, Integer, String, Text, Float, DateTime
from sqlalchemy.orm import declarative_base, sessionmaker, Session
from cryptography.fernet import Fernet
import httpx

# -- Configuration --
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434/api")
AUTH_SERVICE_URL = os.environ.get("AUTH_SERVICE_URL", "http://127.0.0.1:8001")
ENCRYPTION_KEY = os.environ.get("ENCRYPTION_KEY", Fernet.generate_key().decode())

DEFAULT_SYSTEM_PROMPT = (
    "شما یک دستیار هوش مصنوعی فارسی‌زبان و بسیار توانمند، دقیق و محترم هستید. "
    "پاسخ‌های خود را شفاف، ساختاریافته، کامل و مستند ارائه دهید. "
    "در صورت نیاز به کدنویسی، از بلوک‌های کد استاندارد با ذکر نام زبان استفاده کنید."
)

os.makedirs("data", exist_ok=True)
SQLALCHEMY_DATABASE_URL = "sqlite:///./data/chat.db"

# -- Database Setup --
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

class ConversationDB(Base):
    __tablename__ = "conversations"
    id = Column(String, primary_key=True, index=True)
    username = Column(String, index=True, nullable=False)
    title = Column(String, default="گفتگوی جدید")
    model = Column(String, default="default")
    system_prompt = Column(Text, nullable=True)
    temperature = Column(Float, default=0.7)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class ChatMessageDB(Base):
    __tablename__ = "messages"
    id = Column(Integer, primary_key=True, index=True)
    conversation_id = Column(String, index=True, nullable=True)
    username = Column(String, index=True, nullable=False)
    role = Column(String, nullable=False)  # 'user', 'assistant', 'system'
    encrypted_content = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

Base.metadata.create_all(bind=engine)

fernet = Fernet(ENCRYPTION_KEY.encode())

# -- Pydantic Models --
class Message(BaseModel):
    id: Optional[int] = None
    role: str
    content: str
    created_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)

class SessionCreate(BaseModel):
    title: Optional[str] = "گفتگوی جدید"
    model: Optional[str] = "default"
    system_prompt: Optional[str] = None
    temperature: Optional[float] = 0.7

class SessionUpdate(BaseModel):
    title: Optional[str] = None
    model: Optional[str] = None
    system_prompt: Optional[str] = None
    temperature: Optional[float] = None

class SessionOut(BaseModel):
    id: str
    title: str
    model: str
    system_prompt: Optional[str] = None
    temperature: float
    created_at: datetime
    updated_at: datetime
    message_count: Optional[int] = 0
    last_message: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)

class SessionDetailOut(BaseModel):
    id: str
    title: str
    model: str
    system_prompt: Optional[str] = None
    temperature: float
    created_at: datetime
    updated_at: datetime
    messages: List[Message]

    model_config = ConfigDict(from_attributes=True)

class SendMessageRequest(BaseModel):
    content: str
    model: Optional[str] = None
    system_prompt: Optional[str] = None
    temperature: Optional[float] = None

# Legacy chat request for backwards compatibility
class LegacyChatRequest(BaseModel):
    messages: List[Message]
    model: str = "default"
    temperature: Optional[float] = 0.7

# -- Helper Functions --
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

async def verify_user(authorization: str = Header(None)):
    if not authorization:
        raise HTTPException(status_code=401, detail="Missing Authorization Header")

    async with httpx.AsyncClient(timeout=10.0) as client:
        try:
            resp = await client.get(f"{AUTH_SERVICE_URL}/verify_token", headers={"Authorization": authorization})
            if resp.status_code != 200:
                raise HTTPException(status_code=401, detail="Invalid Token")
            return resp.json()
        except httpx.RequestError:
            raise HTTPException(status_code=503, detail="Auth Service Unavailable")

def encrypt_message(content: str) -> str:
    return fernet.encrypt(content.encode("utf-8")).decode("utf-8")

def decrypt_message(encrypted_content: str) -> str:
    try:
        return fernet.decrypt(encrypted_content.encode("utf-8")).decode("utf-8")
    except Exception:
        return "[Error: Unable to decrypt message content]"

def save_message(db: Session, username: str, role: str, content: str, conversation_id: Optional[str] = None) -> ChatMessageDB:
    enc_content = encrypt_message(content)
    msg = ChatMessageDB(
        conversation_id=conversation_id,
        username=username,
        role=role,
        encrypted_content=enc_content,
        created_at=datetime.utcnow()
    )
    db.add(msg)
    db.commit()
    db.refresh(msg)
    return msg

# -- FastAPI App --
app = FastAPI(title="Chat Service", version="2.0.0")

@app.get("/health")
def health_check():
    return {"status": "ok", "service": "chat_service"}

@app.get("/models")
async def get_available_models(user_info: dict = Depends(verify_user)):
    """Fetch all available models directly from Ollama."""
    async with httpx.AsyncClient(timeout=10.0) as client:
        try:
            resp = await client.get(f"{OLLAMA_URL}/tags")
            if resp.status_code == 200:
                data = resp.json()
                return data.get("models", [])
            return []
        except Exception as e:
            return []

@app.get("/sessions", response_model=List[SessionOut])
def get_sessions(user_info: dict = Depends(verify_user), db: Session = Depends(get_db)):
    username = user_info["username"]
    sessions = db.query(ConversationDB).filter(ConversationDB.username == username).order_by(ConversationDB.updated_at.desc()).all()
    
    result = []
    for s in sessions:
        msgs = db.query(ChatMessageDB).filter(ChatMessageDB.conversation_id == s.id).order_by(ChatMessageDB.id.desc()).all()
        msg_count = len(msgs)
        last_preview = None
        if msgs:
            last_preview = decrypt_message(msgs[0].encrypted_content)[:60]
            
        result.append(SessionOut(
            id=s.id,
            title=s.title,
            model=s.model,
            system_prompt=s.system_prompt,
            temperature=s.temperature,
            created_at=s.created_at,
            updated_at=s.updated_at,
            message_count=msg_count,
            last_message=last_preview
        ))
    return result

@app.post("/sessions", response_model=SessionOut)
def create_session(data: SessionCreate, user_info: dict = Depends(verify_user), db: Session = Depends(get_db)):
    username = user_info["username"]
    new_id = str(uuid.uuid4())
    
    session = ConversationDB(
        id=new_id,
        username=username,
        title=data.title or "گفتگوی جدید",
        model=data.model or "default",
        system_prompt=data.system_prompt or DEFAULT_SYSTEM_PROMPT,
        temperature=data.temperature if data.temperature is not None else 0.7,
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow()
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    
    return SessionOut(
        id=session.id,
        title=session.title,
        model=session.model,
        system_prompt=session.system_prompt,
        temperature=session.temperature,
        created_at=session.created_at,
        updated_at=session.updated_at,
        message_count=0,
        last_message=None
    )

@app.get("/sessions/{session_id}", response_model=SessionDetailOut)
def get_session_detail(session_id: str, user_info: dict = Depends(verify_user), db: Session = Depends(get_db)):
    username = user_info["username"]
    session = db.query(ConversationDB).filter(ConversationDB.id == session_id, ConversationDB.username == username).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
        
    messages_db = db.query(ChatMessageDB).filter(ChatMessageDB.conversation_id == session_id).order_by(ChatMessageDB.id.asc()).all()
    
    decrypted_msgs = []
    for m in messages_db:
        content = decrypt_message(m.encrypted_content)
        decrypted_msgs.append(Message(
            id=m.id,
            role=m.role,
            content=content,
            created_at=m.created_at
        ))
        
    return SessionDetailOut(
        id=session.id,
        title=session.title,
        model=session.model,
        system_prompt=session.system_prompt,
        temperature=session.temperature,
        created_at=session.created_at,
        updated_at=session.updated_at,
        messages=decrypted_msgs
    )

@app.put("/sessions/{session_id}", response_model=SessionOut)
def update_session(session_id: str, update: SessionUpdate, user_info: dict = Depends(verify_user), db: Session = Depends(get_db)):
    username = user_info["username"]
    session = db.query(ConversationDB).filter(ConversationDB.id == session_id, ConversationDB.username == username).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    if update.title is not None:
        session.title = update.title
    if update.model is not None:
        session.model = update.model
    if update.system_prompt is not None:
        session.system_prompt = update.system_prompt
    if update.temperature is not None:
        session.temperature = update.temperature

    session.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(session)
    return SessionOut(
        id=session.id,
        title=session.title,
        model=session.model,
        system_prompt=session.system_prompt,
        temperature=session.temperature,
        created_at=session.created_at,
        updated_at=session.updated_at,
        message_count=db.query(ChatMessageDB).filter(ChatMessageDB.conversation_id == session.id).count()
    )

@app.delete("/sessions/{session_id}")
def delete_session(session_id: str, user_info: dict = Depends(verify_user), db: Session = Depends(get_db)):
    username = user_info["username"]
    session = db.query(ConversationDB).filter(ConversationDB.id == session_id, ConversationDB.username == username).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
        
    db.query(ChatMessageDB).filter(ChatMessageDB.conversation_id == session_id).delete()
    db.delete(session)
    db.commit()
    return {"status": "success", "message": "Conversation deleted"}

@app.delete("/sessions")
def clear_all_sessions(user_info: dict = Depends(verify_user), db: Session = Depends(get_db)):
    username = user_info["username"]
    session_ids = [s.id for s in db.query(ConversationDB).filter(ConversationDB.username == username).all()]
    if session_ids:
        db.query(ChatMessageDB).filter(ChatMessageDB.conversation_id.in_(session_ids)).delete(synchronize_session=False)
        db.query(ConversationDB).filter(ConversationDB.username == username).delete()
        db.commit()
    return {"status": "success", "message": "All conversations deleted"}

@app.get("/sessions/{session_id}/export")
def export_session(session_id: str, format: str = "markdown", user_info: dict = Depends(verify_user), db: Session = Depends(get_db)):
    username = user_info["username"]
    session = db.query(ConversationDB).filter(ConversationDB.id == session_id, ConversationDB.username == username).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
        
    messages_db = db.query(ChatMessageDB).filter(ChatMessageDB.conversation_id == session_id).order_by(ChatMessageDB.id.asc()).all()
    
    if format == "json":
        export_data = {
            "title": session.title,
            "model": session.model,
            "system_prompt": session.system_prompt,
            "created_at": session.created_at.isoformat(),
            "messages": [
                {
                    "role": m.role,
                    "content": decrypt_message(m.encrypted_content),
                    "created_at": m.created_at.isoformat() if m.created_at else None
                }
                for m in messages_db
            ]
        }
        return JSONResponse(
            content=export_data,
            headers={"Content-Disposition": f'attachment; filename="chat_{session_id}.json"'}
        )
    else:
        # Markdown format
        md_lines = [
            f"# {session.title}",
            f"**Model:** {session.model} | **Date:** {session.created_at.strftime('%Y-%m-%d %H:%M')}",
            f"**System Prompt:** {session.system_prompt or 'Default'}",
            "",
            "---",
            ""
        ]
        for m in messages_db:
            role_title = "🧑 **User**" if m.role == "user" else "🤖 **Assistant**"
            content = decrypt_message(m.encrypted_content)
            md_lines.append(f"### {role_title}")
            md_lines.append(content)
            md_lines.append("")
            md_lines.append("---")
            md_lines.append("")

        return PlainTextResponse(
            "\n".join(md_lines),
            headers={"Content-Disposition": f'attachment; filename="chat_{session_id}.md"'}
        )

@app.post("/sessions/{session_id}/chat")
async def chat_session(
    session_id: str,
    request: SendMessageRequest,
    user_info: dict = Depends(verify_user),
    db: Session = Depends(get_db)
):
    username = user_info["username"]
    session = db.query(ConversationDB).filter(ConversationDB.id == session_id, ConversationDB.username == username).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    user_text = request.content.strip()
    if not user_text:
        raise HTTPException(status_code=400, detail="Message content cannot be empty")

    # Save incoming user message
    save_message(db, username, "user", user_text, conversation_id=session_id)

    # Auto-generate title if this is the first message or default title
    msg_count = db.query(ChatMessageDB).filter(ChatMessageDB.conversation_id == session_id).count()
    if session.title in ["گفتگوی جدید", "New Chat"] or msg_count <= 2:
        clean_title = user_text[:35].replace("\n", " ")
        if len(user_text) > 35:
            clean_title += "..."
        session.title = clean_title
        session.updated_at = datetime.utcnow()
        db.commit()

    # Load history for context
    messages_db = db.query(ChatMessageDB).filter(ChatMessageDB.conversation_id == session_id).order_by(ChatMessageDB.id.asc()).all()
    history_payload = []
    
    # System prompt
    sys_prompt = request.system_prompt or session.system_prompt or DEFAULT_SYSTEM_PROMPT
    if sys_prompt:
        history_payload.append({"role": "system", "content": sys_prompt})
        
    for m in messages_db:
        history_payload.append({
            "role": m.role,
            "content": decrypt_message(m.encrypted_content)
        })

    model_to_use = request.model or session.model
    if model_to_use == "default":
        # Check first available model in Ollama if 'default'
        async with httpx.AsyncClient(timeout=5.0) as client:
            try:
                resp = await client.get(f"{OLLAMA_URL}/tags")
                if resp.status_code == 200:
                    models = resp.json().get("models", [])
                    if models:
                        model_to_use = models[0]["name"]
            except Exception:
                pass

    temperature = request.temperature if request.temperature is not None else session.temperature

    payload = {
        "model": model_to_use,
        "messages": history_payload,
        "options": {
            "temperature": temperature
        },
        "stream": True
    }

    async def generate_response():
        full_assistant_response = ""
        try:
            async with httpx.AsyncClient(timeout=600.0) as client:
                async with client.stream("POST", f"{OLLAMA_URL}/chat", json=payload) as response:
                    if response.status_code != 200:
                        err_text = await response.aread()
                        err_msg = f"\n[خطای Ollama ({response.status_code}): {err_text.decode('utf-8', errors='ignore')}]"
                        yield err_msg
                        full_assistant_response += err_msg
                        return

                    async for chunk in response.aiter_lines():
                        if chunk:
                            try:
                                data = json.loads(chunk)
                                delta = data.get("message", {}).get("content", "")
                                if delta:
                                    full_assistant_response += delta
                                    yield delta
                            except json.JSONDecodeError:
                                pass
        except Exception as e:
            err_msg = f"\n[خطا در برقراری ارتباط با مدل: {str(e)}]"
            yield err_msg
            full_assistant_response += err_msg

        if full_assistant_response:
            try:
                db_gen = SessionLocal()
                save_message(db_gen, username, "assistant", full_assistant_response, conversation_id=session_id)
                sess = db_gen.query(ConversationDB).filter(ConversationDB.id == session_id).first()
                if sess:
                    sess.updated_at = datetime.utcnow()
                    db_gen.commit()
                db_gen.close()
            except Exception as e:
                print(f"Failed to save assistant message: {e}")

    return StreamingResponse(generate_response(), media_type="text/plain; charset=utf-8")

# -- Legacy Endpoints for Backwards Compatibility --
@app.get("/history", response_model=List[Message])
def get_legacy_history(user_info: dict = Depends(verify_user), db: Session = Depends(get_db)):
    username = user_info["username"]
    messages_db = db.query(ChatMessageDB).filter(ChatMessageDB.username == username).order_by(ChatMessageDB.id).all()
    history = []
    for m in messages_db:
        content = decrypt_message(m.encrypted_content)
        history.append(Message(id=m.id, role=m.role, content=content, created_at=m.created_at))
    return history

@app.delete("/history")
def clear_legacy_history(user_info: dict = Depends(verify_user), db: Session = Depends(get_db)):
    username = user_info["username"]
    db.query(ChatMessageDB).filter(ChatMessageDB.username == username).delete()
    db.commit()
    return {"status": "cleared"}

@app.post("/chat")
async def legacy_chat(request: LegacyChatRequest, user_info: dict = Depends(verify_user), db: Session = Depends(get_db)):
    username = user_info["username"]
    if not request.messages:
        raise HTTPException(status_code=400, detail="Messages cannot be empty")

    last_user_msg = request.messages[-1]
    if last_user_msg.role == "user":
        save_message(db, username, "user", last_user_msg.content)

    final_messages = [{"role": "system", "content": DEFAULT_SYSTEM_PROMPT}] + [m.model_dump() if hasattr(m, 'model_dump') else m.dict() for m in request.messages]

    payload = {
        "model": request.model,
        "messages": final_messages,
        "options": {"temperature": request.temperature or 0.7},
        "stream": True
    }

    async def generate_response():
        full_assistant_response = ""
        try:
            async with httpx.AsyncClient(timeout=300.0) as client:
                async with client.stream("POST", f"{OLLAMA_URL}/chat", json=payload) as response:
                    if response.status_code != 200:
                        yield f"Ollama Error: {response.status_code}"
                        return
                    async for chunk in response.aiter_lines():
                        if chunk:
                            try:
                                data = json.loads(chunk)
                                delta = data.get("message", {}).get("content", "")
                                if delta:
                                    full_assistant_response += delta
                                    yield delta
                            except json.JSONDecodeError:
                                pass
        except Exception as e:
            yield f"\n[Error: {str(e)}]"
            full_assistant_response += f"\n[Error: {str(e)}]"

        if full_assistant_response:
            try:
                db_gen = SessionLocal()
                save_message(db_gen, username, "assistant", full_assistant_response)
                db_gen.close()
            except Exception as e:
                print(f"Failed to save assistant message: {e}")

    return StreamingResponse(generate_response(), media_type="text/plain; charset=utf-8")
